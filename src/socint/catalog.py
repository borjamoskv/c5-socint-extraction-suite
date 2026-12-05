"""The 80 additional providers, grouped by eight explicit coverage families.

This catalog describes implemented adapters, not a claim that every service is
public or that authenticated operations have been verified with live credentials.
"""
from collections import Counter
from copy import deepcopy
from importlib import import_module
from urllib.parse import parse_qsl, unquote, urlsplit

from .feeds import BLOG_PLATFORMS, detect_blog_platform, fetch_blog


FAMILIES = ('social', 'forums', 'blogs', 'video', 'messaging', 'code', 'markets', 'wikis')
MODULES = {family: '.platform_' + family for family in FAMILIES if family != 'blogs'}
BLOG_EXAMPLES = {
    'wordpress': ('WordPress', 'https://wordpress.org/news/'),
    'ghost': ('Ghost', 'https://ghost.org/changelog/'),
    'medium': ('Medium', 'https://medium.com/@medium'),
    'devto': ('DEV Community', 'https://dev.to'),
    'blogger': ('Blogger', 'https://blogger.googleblog.com'),
    'livejournal': ('LiveJournal', 'https://ohnotheydidnt.livejournal.com'),
    'dreamwidth': ('Dreamwidth', 'https://dw-news.dreamwidth.org'),
    'writeas': ('Write.as', 'https://write.as/blog'),
    'bearblog': ('Bear Blog', 'https://herman.bearblog.dev'),
    'tumblr': ('Tumblr', 'https://engineering.tumblr.com'),
}
_SECRET_PARAMETERS = frozenset((
    'access_token', 'oauth_token', 'token', 'api_key', 'api-key', 'apikey',
    'authorization', 'password', 'secret', 'api_secret', 'signature', 'key',
    'auth', 'client_secret', 'refresh_token', 'id_token',
    'x-amz-signature',
))


def _modules():
    # Import errors are intentional: a missing adapter must not silently reduce
    # the advertised inventory. Lazy imports avoid a core/adapter import cycle.
    return {family: import_module(name, __package__) for family, name in MODULES.items()}


def definitions():
    """Return a detached, serializable description of all 80 new providers."""
    result = {}
    for family, module in _modules().items():
        for slug, definition in module.PLATFORMS.items():
            if slug in result or definition.get('family') != family:
                raise ValueError('Duplicate provider or inconsistent family in catalog')
            result[slug] = deepcopy(definition)
    for slug, domains in BLOG_PLATFORMS.items():
        if slug in result:
            raise ValueError('Blog selector collides with another provider')
        name, example = BLOG_EXAMPLES[slug]
        result[slug] = {
            'name': name, 'family': 'blogs', 'domains': list(domains),
            'example_url': example,
            'docs_url': 'https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md',
            'access': 'public', 'credentials_env': [],
            'coverage': 'Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill.',
        }
    if Counter(row['family'] for row in result.values()) != Counter({family: 10 for family in FAMILIES}):
        raise ValueError('The expansion requires exactly ten providers in each of eight families')
    required = {'name', 'family', 'domains', 'example_url', 'docs_url', 'access', 'coverage'}
    for row in result.values():
        if not required.issubset(row) or row['access'] not in ('public', 'token', 'instance_token'):
            raise ValueError('Incomplete provider contract')
    return result


def _safe_http_url(value, field='URL'):
    if not isinstance(value, str):
        raise ValueError(f'{field} must be an HTTP(S) URL')
    parsed = urlsplit(value)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError(f'{field} must be an HTTP(S) URL without embedded credentials')
    fragment = unquote(parsed.fragment).lstrip('?')
    parameters = parse_qsl(parsed.query, keep_blank_values=True)
    parameters += parse_qsl(fragment, keep_blank_values=True)
    if '?' in fragment:
        parameters += parse_qsl(fragment.split('?', 1)[1], keep_blank_values=True)
    if any(key.lower() in _SECRET_PARAMETERS for key, _ in parameters):
        raise ValueError(f'{field} must not contain credential query or fragment parameters')
    return parsed


def _record_content(item, depth=0):
    """Accept real text/metadata, media references or attributed nested renotes."""
    if not isinstance(item, dict) or not (item.get('id') is not None or item.get('url')):
        raise ValueError('Record has no source identifier or URL')
    if item.get('url') is not None:
        _safe_http_url(item['url'], 'Record URL')
    if item.get('source_url') is not None:
        _safe_http_url(item['source_url'], 'Record source URL')
    usable = any(item.get(field) not in (None, '', []) for field in ('title', 'text', 'name', 'price', 'probability'))
    attachments = item.get('attachments') or []
    if not isinstance(attachments, list):
        raise ValueError('Record attachments must be a list')
    for attachment in attachments:
        if not isinstance(attachment, dict) or not attachment.get('url'):
            raise ValueError('Attachment has no source URL')
        _safe_http_url(attachment['url'], 'Attachment URL')
        usable = True
    if item.get('renote') is not None:
        if depth >= 3:
            raise ValueError('Nested renote depth exceeds the capture contract')
        usable = _record_content(item['renote'], depth + 1) or usable
    return usable


def validate_target(url):
    """Validate a target before dispatch without echoing credentials in errors."""
    return _safe_http_url(url, 'Target URL')


def detect(url):
    """Detect known managed hosts; custom/self-hosted domains need --platform."""
    try:
        _safe_http_url(url)
    except ValueError:
        return None
    matches = set()
    blog = detect_blog_platform(url)
    if blog:
        matches.add(blog)
    for module in _modules().values():
        match = module.detect(url)
        if match:
            if match not in module.PLATFORMS:
                raise ValueError('Provider detection returned an unregistered selector')
            matches.add(match)
    if len(matches) > 1:
        raise ValueError('Ambiguous platform; select --platform explicitly')
    return next(iter(matches), None)


def validate_capture(platform, data, limit=None):
    """Validate common extraction guarantees without altering sealed evidence."""
    definition = definitions().get(platform)
    if definition is None:
        raise ValueError('Unknown expansion platform')
    if not isinstance(data, dict) or data.get('platform') != platform or data.get('family') != definition['family']:
        raise ValueError('Capture does not match the requested platform and family')
    if data.get('error') or data.get('extraction_status') not in (
        'public_api', 'public_feed', 'authenticated_api', 'metadata_only', 'directory_only'
    ):
        raise ValueError('Adapter returned an error or an unknown extraction status')
    _safe_http_url(data.get('url'), 'Capture URL')
    _safe_http_url(data.get('source_url'), 'Source URL')
    key = 'posts' if definition['family'] == 'blogs' else 'items'
    items = data.get(key)
    if not isinstance(items, list) or not items:
        raise ValueError('Adapter returned no records')
    if limit is not None and (limit < 1 or len(items) > limit):
        raise ValueError('Adapter exceeded the requested item limit')
    for item in items:
        if not _record_content(item):
            raise ValueError('Record contains no usable source data')
    return data


def fetch(platform, url, limit, get):
    """Invoke an implemented adapter and enforce the common capture contract."""
    validate_target(url)
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError('Limit must be a positive integer')
    definition = definitions().get(platform)
    if definition is None:
        raise ValueError('Unknown expansion platform')
    if definition['family'] == 'blogs':
        data = fetch_blog(platform, url, limit, get)
    else:
        data = _modules()[definition['family']].fetch(platform, url, limit, get)
    return validate_capture(platform, data, limit)
