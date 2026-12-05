"""Public revision metadata from ten distinct wiki/knowledge services.

These services share MediaWiki. A service is counted once, irrespective of how
many tenant wikis or language editions it hosts. No article bodies are fetched.
"""
import json
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit


_API_DOCS = 'https://www.mediawiki.org/wiki/API:Revisions'
_COVERAGE = ('Public page revision IDs, edit summaries, supplied editor names and '
             'timestamps. No article body, media download, deleted revision or '
             'claim of editorial consensus.')


def _service(name, domains, example_url, api_path, article_prefix='/wiki/', docs_url=_API_DOCS):
    return {'name': name, 'family': 'wikis', 'domains': domains,
            'example_url': example_url, 'docs_url': docs_url, 'access': 'public',
            'coverage': _COVERAGE, 'api_path': api_path,
            'article_prefix': article_prefix, 'engine': 'MediaWiki'}


PLATFORMS = {
    'wikidata': _service('Wikidata', ['wikidata.org'],
                        'https://www.wikidata.org/wiki/Q42', '/w/api.php'),
    'fandom': _service('Fandom', ['fandom.com'],
                      'https://starwars.fandom.com/wiki/Darth_Vader', '/api.php'),
    'miraheze': _service('Miraheze', ['miraheze.org'],
                        'https://meta.miraheze.org/wiki/Miraheze', '/w/api.php'),
    'wikigg': _service('wiki.gg', ['wiki.gg'],
                      'https://terraria.wiki.gg/wiki/Terraria', '/api.php'),
    'archwiki': _service('ArchWiki', ['wiki.archlinux.org'],
                        'https://wiki.archlinux.org/title/Arch_Linux', '/api.php', '/title/'),
    'wikisource': _service('Wikisource', ['wikisource.org'],
                          'https://en.wikisource.org/wiki/The_Time_Machine', '/w/api.php'),
    'uesp': _service('UESP', ['uesp.net'],
                    'https://en.uesp.net/wiki/Skyrim:Skyrim', '/w/api.php'),
    'openstreetmap': _service('OpenStreetMap Wiki', ['wiki.openstreetmap.org'],
                             'https://wiki.openstreetmap.org/wiki/Map_features', '/w/api.php'),
    'wiktionary': _service('Wiktionary', ['wiktionary.org'],
                          'https://en.wiktionary.org/wiki/dictionary', '/w/api.php'),
    'commons': _service('Wikimedia Commons', ['commons.wikimedia.org'],
                       'https://commons.wikimedia.org/wiki/Commons:Welcome', '/w/api.php',
                       docs_url='https://commons.wikimedia.org/wiki/Commons:API'),
}


def _host_matches(host, definition):
    return any(host == domain or host.endswith('.' + domain)
               for domain in definition['domains'])


def detect(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password:
            return None
        host = (parsed.hostname or '').lower()
    except ValueError:
        return None
    return next((platform for platform, definition in PLATFORMS.items()
                 if _host_matches(host, definition)), None)


def _target(platform, url):
    if platform not in PLATFORMS:
        raise ValueError('Unknown wiki platform')
    parsed = urlsplit(url)
    host = (parsed.hostname or '').lower()
    definition = PLATFORMS[platform]
    if (parsed.scheme not in ('http', 'https') or parsed.username or parsed.password
            or not _host_matches(host, definition) or parsed.port not in (None, 80, 443)):
        raise ValueError('Use a public article URL belonging to the selected wiki service')
    params = parse_qs(parsed.query, keep_blank_values=True)
    if any(key in params for key in ('oldid', 'diff')):
        raise ValueError('Revision-specific URLs are not supported; use the article URL')
    prefix = definition['article_prefix']
    if parsed.path.startswith(prefix):
        title = unquote(parsed.path[len(prefix):])
    elif parsed.path.endswith('/index.php'):
        titles = params.get('title', [])
        title = titles[0] if len(titles) == 1 else ''
    else:
        raise ValueError('Use a wiki article URL or index.php?title=Article')
    if not title or '|' in title or any(ord(char) < 32 for char in title):
        raise ValueError('A single nonempty wiki page title is required')
    # Known public services are queried over HTTPS; no credentials are used.
    return definition, 'https://' + host, title.replace('_', ' ')


def fetch(platform, url, limit, get):
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError('Wiki revision limit must be a positive integer')
    definition, origin, title = _target(platform, url)
    source_url = origin + definition['api_path'] + '?' + urlencode({
        'action': 'query', 'prop': 'revisions', 'titles': title,
        'rvprop': 'ids|timestamp|user|comment|size', 'rvlimit': min(limit, 500),
        'format': 'json', 'formatversion': 2, 'redirects': 1, 'maxlag': 5,
    })
    _, body, _ = get(source_url, headers={'Accept': 'application/json'})
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError('Wiki API response is not an object')
    if data.get('error'):
        error = data['error']
        code = error.get('code', 'unknown') if isinstance(error, dict) else 'unknown'
        raise RuntimeError(f'Wiki API error: {code}')
    query = data.get('query')
    if not isinstance(query, dict):
        raise ValueError('Wiki API response has no page query')
    pages = query.get('pages')
    # Some older installations ignore formatversion; support their page map.
    if isinstance(pages, dict):
        pages = list(pages.values())
    if not isinstance(pages, list) or len(pages) != 1 or not isinstance(pages[0], dict):
        raise ValueError('Expected exactly one wiki page')
    page = pages[0]
    if 'missing' in page or 'invalid' in page:
        raise RuntimeError(f'Wiki page unavailable: {title}')
    page_id = page.get('pageid')
    resolved_title = page.get('title')
    if type(page_id) is not int or page_id <= 0 or not isinstance(resolved_title, str) or not resolved_title:
        raise ValueError('Wiki page has no valid identifier or title')
    revisions = page.get('revisions')
    if not isinstance(revisions, list) or not revisions:
        raise RuntimeError('No accessible wiki revisions returned')
    page_url = origin + definition['article_prefix'] + quote(resolved_title.replace(' ', '_'), safe='/:()')
    items = []
    seen = set()
    for revision in revisions:
        if not isinstance(revision, dict):
            raise ValueError('Invalid wiki revision')
        revision_id = revision.get('revid')
        if type(revision_id) is not int or revision_id <= 0:
            raise ValueError('Wiki revision has no valid identifier')
        if revision_id in seen:
            continue
        seen.add(revision_id)
        comment_hidden = 'commenthidden' in revision
        author_hidden = 'userhidden' in revision
        comment = None if comment_hidden else revision.get('comment')
        if comment is not None and not isinstance(comment, str):
            raise ValueError('Invalid wiki edit summary')
        items.append({
            'id': str(revision_id), 'page_id': page_id,
            'url': page_url + '?' + urlencode({'oldid': revision_id}),
            'title': resolved_title, 'text': comment or '', 'edit_summary': comment,
            'author': None if author_hidden else revision.get('user'),
            'created_at': revision.get('timestamp'),
            'parent_id': revision.get('parentid'), 'size_bytes': revision.get('size'),
            'author_hidden': author_hidden, 'comment_hidden': comment_hidden,
            'content_scope': 'revision_metadata',
        })
        if len(items) >= min(limit, 500):
            break
    if not items:
        raise RuntimeError('No usable wiki revisions returned')
    text = '\n'.join(item['text'] for item in items if item['text'])
    return {
        'platform': platform, 'family': 'wikis', 'type': 'page_revisions',
        'url': page_url, 'requested_url': url, 'source_url': source_url,
        'title': resolved_title, 'page_id': page_id, 'items': items,
        'total_revisions': len(items), 'text': text, 'content': text,
        'extraction_status': 'public_api', 'content_scope': 'revision_metadata',
        'coverage': definition['coverage'], 'continuation': data.get('continue'),
    }
