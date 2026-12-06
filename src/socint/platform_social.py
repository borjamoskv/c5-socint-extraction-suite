"""Ten social services, with explicit public and authenticated read boundaries."""
import json
import os
import re
from urllib.parse import parse_qs, quote, urlencode, urlsplit, urlunsplit

from .feeds import _plain


def _spec(name, domains, example, docs, access, coverage, credentials=()):
    return {'name': name, 'family': 'social', 'domains': domains,
            'example_url': example, 'docs_url': docs, 'access': access,
            'coverage': coverage, 'credentials_env': list(credentials)}


PLATFORMS = {
    'tiktok': _spec('TikTok', ['tiktok.com'],
        'https://www.tiktok.com/@scout2015/video/6718335390845095173',
        'https://developers.tiktok.com/doc/tiktok-api-v2-video-query/', 'token',
        'Authorized own-video metadata through Display API. Player-only oEmbed is not evidence of video content.',
        ('SOCINT_TIKTOK_ACCESS_TOKEN',)),
    'flickr': _spec('Flickr', ['flickr.com'],
        'https://www.flickr.com/services/feeds/photos_public.gne?tags=nature',
        'https://www.flickr.com/services/feeds/docs/photos_public/', 'public',
        'Public photo-feed titles, descriptions, authors and dates; not image downloads.'),
    'deviantart': _spec('DeviantArt', ['deviantart.com', 'sta.sh'],
        'https://www.deviantart.com/team/art/Fella-Celebrates-100k-971957229',
        'https://deviantart.readme.io/docs/oembed', 'public',
        'oEmbed artwork metadata only; not full image content or comments.'),
    'pixelfed': _spec('Pixelfed', ['pixelfed.social'], 'https://pixelfed.social',
        'https://developers.pixelfed.org/api/timelines', 'instance_token',
        'Local public timeline or public status, using an origin-bound user token.',
        ('SOCINT_PIXELFED_ACCESS_TOKEN', 'SOCINT_PIXELFED_ORIGIN')),
    'akkoma': _spec('Akkoma', ['pleroma.envs.net'], 'https://pleroma.envs.net',
        'https://docs.akkoma.dev/stable/backend/API/', 'public',
        'Local public timeline or public status through its Mastodon-compatible API.'),
    'misskey': _spec('Misskey', ['misskey.io'], 'https://misskey.io',
        'https://misskey-hub.net/en/docs/for-developers/api/', 'public',
        'Public local notes or a specific note. Instance policy may disable public timelines.'),
    'friendica': _spec('Friendica', ['friendica.world'], 'https://friendica.world',
        'https://wiki.friendi.ca/docs/api-mastodon', 'public',
        'Local public timeline through the Mastodon-compatible API.'),
    'linkedin': _spec('LinkedIn', ['linkedin.com'], 'https://www.linkedin.com/me',
        'https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2',
        'token', 'Own authenticated member name and identifier through OIDC userinfo; no arbitrary profile scraping.',
        ('SOCINT_LINKEDIN_ACCESS_TOKEN',)),
    'pinterest': _spec('Pinterest', ['pinterest.com'], 'https://www.pinterest.com/me',
        'https://developers.pinterest.com/docs/api/v5/pins-list/', 'token',
        'Pins available to the authorized account. No private-board or secret-pin scope is requested.',
        ('SOCINT_PINTEREST_ACCESS_TOKEN',)),
    'threads': _spec('Threads', ['threads.com', 'threads.net'], 'https://www.threads.com/me',
        'https://developers.facebook.com/documentation/threads/retrieve-and-discover-posts/retrieve-posts',
        'token', 'Own app-scoped posts; not arbitrary public-profile discovery.',
        ('SOCINT_THREADS_ACCESS_TOKEN',)),
}
FEDERATED = ('pixelfed', 'akkoma', 'friendica')


def _url(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('A public HTTP(S) target without credentials is required')
    return parsed


def _domain(host, domains):
    return any(host == d or host.endswith('.' + d) for d in domains)


def detect(url):
    try:
        host = (_url(url).hostname or '').lower()
    except ValueError:
        return None
    for name, spec in PLATFORMS.items():
        if _domain(host, spec['domains']):
            return name
    return None


def _token(platform):
    name = 'SOCINT_' + platform.upper() + '_ACCESS_TOKEN'
    raw = os.environ.get(name, '')
    if any(ord(char) < 32 or ord(char) > 126 for char in raw):
        raise ValueError('Invalid credential value in ' + name)
    token = raw.strip()
    if not token:
        raise RuntimeError('credentials_required: ' + name)
    if ' ' in token:
        raise ValueError('Invalid credential value in ' + name)
    return {'Authorization': 'Bearer ' + token}


def _json(get, url, headers=None, data=None):
    kwargs = {'headers': headers or {}, 'timeout': 12, 'max_retries': 0}
    if data is not None:
        kwargs['headers'] = dict(kwargs['headers'], **{'Content-Type': 'application/json'})
        kwargs.update(method='POST', data=json.dumps(data).encode('utf-8'))
    _, body, _ = get(url, **kwargs)
    response = json.loads(body)
    if not isinstance(response, (dict, list)):
        raise ValueError('Upstream did not return a JSON object or array')
    if isinstance(response, dict) and response.get('error'):
        error = response['error']
        if not isinstance(error, dict) or error.get('code') != 'ok':
            raise RuntimeError('The upstream API returned an error')
    return response


def _item(identifier, url, text='', title=None, author=None, created_at=None, **extra):
    if identifier is None or not str(identifier):
        raise ValueError('Missing source item identifier')
    parsed = _url(url)
    return dict(id=str(identifier), url=urlunsplit(parsed._replace(fragment='')),
                title=title, text=text or '', author=author, created_at=created_at, **extra)


def _statuses(rows, limit):
    if not isinstance(rows, list):
        raise ValueError('Expected a status array')
    items = []
    for row in rows[:limit]:
        if not isinstance(row, dict) or not row.get('id') or not row.get('url'):
            raise ValueError('Malformed status response')
        # Authenticated instances may return non-public records on direct status reads.
        if row.get('visibility') not in ('public', 'unlisted'):
            continue
        account = row.get('account') or {}
        media = row.get('media_attachments') or []
        items.append(_item(row['id'], row['url'], _plain(row.get('content')),
                           author=account.get('acct') or account.get('username'),
                           created_at=row.get('created_at'), visibility=row.get('visibility'),
                           media_count=len(media), reblog_id=(row.get('reblog') or {}).get('id')))
    return items


def _federated(platform, parsed, limit, get):
    origin = urlunsplit(parsed._replace(path='', query='', fragment=''))
    headers = {}
    if platform == 'pixelfed':
        headers = _token(platform)
        bound_origin = os.environ.get('SOCINT_PIXELFED_ORIGIN', '').rstrip('/')
        if not bound_origin:
            raise RuntimeError('credentials_required: SOCINT_PIXELFED_ORIGIN')
        if parsed.scheme != 'https' or bound_origin != origin:
            raise ValueError('Pixelfed token origin does not match the HTTPS target')
    path = parsed.path.rstrip('/')
    status_id = None
    if path:
        if platform == 'akkoma':
            match = re.fullmatch(r'/notice/([A-Za-z0-9-]+)', path)
        elif platform == 'pixelfed':
            match = re.fullmatch(r'/p/[^/]+/(\d+)', path)
        else:
            match = re.fullmatch(r'/api/v1/statuses/(\d+)', path)
        if not match:
            raise ValueError('Use an instance root or supported status URL')
        status_id = match.group(1)
    if status_id:
        endpoint = origin + '/api/v1/statuses/' + quote(status_id, safe='')
        rows = [_json(get, endpoint, headers)]
        if not isinstance(rows[0], dict) or str(rows[0].get('id')) != status_id:
            raise ValueError('Returned status does not match the requested ID')
    else:
        endpoint = origin + '/api/v1/timelines/public?' + urlencode({'limit': min(limit, 40), 'local': 'true'})
        rows = _json(get, endpoint, headers)
    return endpoint, _statuses(rows, limit), 'authenticated_api' if headers else 'public_api'


def _misskey_note(row, origin, depth=0):
    if not isinstance(row, dict) or not row.get('id'):
        raise ValueError('Malformed Misskey note')
    if row.get('visibility') not in ('public', 'home'):
        return None
    user = row.get('user') or {}
    author = user.get('username')
    if author and user.get('host'):
        author += '@' + user['host']
    attachments = []
    for media in row.get('files') or []:
        if not isinstance(media, dict) or not media.get('url'):
            continue
        try:
            _url(media['url'])
        except ValueError:
            continue
        attachments.append({'id': media.get('id'), 'url': media['url'],
                            'mime_type': media.get('type'), 'name': media.get('name'),
                            'description': media.get('comment')})
    # Keep the original author and body separate from the account resharing it.
    # Only normalize source-supplied nested objects; never fetch extra notes.
    renote = None
    if depth < 2 and isinstance(row.get('renote'), dict):
        renote = _misskey_note(row['renote'], origin, depth + 1)
    item = _item(row['id'], row.get('url') or origin + '/notes/' + quote(str(row['id']), safe=''),
                 row.get('text') or '', author=author, created_at=row.get('createdAt'),
                 visibility=row.get('visibility'), attachments=attachments,
                 media_count=len(attachments), renote_id=row.get('renoteId'), renote=renote)
    if not item['text'] and not attachments and not renote:
        return None
    return item


def _misskey(parsed, limit, get):
    origin = urlunsplit(parsed._replace(path='', query='', fragment=''))
    path = parsed.path.rstrip('/')
    if path:
        match = re.fullmatch(r'/notes/([A-Za-z0-9]+)', path)
        if not match:
            raise ValueError('Use a Misskey instance root or /notes/ID URL')
        endpoint = origin + '/api/notes/show'
        rows = [_json(get, endpoint, data={'noteId': match.group(1)})]
        if not isinstance(rows[0], dict) or str(rows[0].get('id')) != match.group(1):
            raise ValueError('Returned note does not match the requested ID')
    else:
        endpoint = origin + '/api/notes/local-timeline'
        rows = _json(get, endpoint, data={'limit': min(limit, 100)})
    if not isinstance(rows, list):
        raise ValueError('Expected a Misskey note array')
    items = []
    for row in rows[:limit]:
        item = _misskey_note(row, origin)
        if item is not None:
            items.append(item)
    return endpoint, items, 'public_api'


def _tiktok(url, parsed, get):
    match = re.fullmatch(r'/@[^/]+/video/(\d+)', parsed.path.rstrip('/'))
    if not match:
        raise ValueError('Use a canonical TikTok /@user/video/ID URL')
    video_id = match.group(1)
    # The current public oEmbed endpoint only generates player configuration.
    # Do not silently turn its echoed input ID into verified video evidence.
    headers = _token('tiktok')
    endpoint = 'https://open.tiktokapis.com/v2/video/query/?' + urlencode({
        'fields': 'id,title,video_description,share_url,create_time,duration'})
    response = _json(get, endpoint, headers, {'filters': {'video_ids': [video_id]}})
    videos = response.get('data', {}).get('videos')
    if not isinstance(videos, list):
        raise ValueError('TikTok did not return video metadata')
    items = [_item(v.get('id'), v.get('share_url') or url, v.get('video_description') or '',
                   title=v.get('title'), created_at=v.get('create_time'), duration=v.get('duration'))
             for v in videos if str(v.get('id')) == video_id]
    return endpoint, items, 'metadata_only'


def _flickr(parsed, limit, get):
    query = parse_qs(parsed.query)
    params = {'format': 'json', 'nojsoncallback': '1'}
    if parsed.path.startswith('/photos/'):
        parts = parsed.path.strip('/').split('/')
        if len(parts) != 2:
            raise ValueError('This Flickr adapter reads photostream feeds, not individual photo or album URLs')
        user = parts[1]
        if not re.fullmatch(r'\d+@N\d+', user):
            raise ValueError('Flickr feeds require a numeric NSID or explicit tags, not an unresolved vanity name')
        if query.get('id') and query['id'] != [user]:
            raise ValueError('Flickr query ID conflicts with the target photostream')
        params['id'] = user
    elif parsed.path not in ('', '/', '/services/feeds/photos_public.gne'):
        raise ValueError('Use Flickr root, /photos/NSID or its public feed URL')
    for key in ('id', 'tags', 'tagmode', 'lang'):
        if query.get(key):
            params[key] = query[key][0]
    if 'ids' in query:
        raise ValueError('This Flickr adapter supports a single NSID, not the ids filter')
    endpoint = 'https://www.flickr.com/services/feeds/photos_public.gne?' + urlencode(params)
    response = _json(get, endpoint)
    rows = response.get('items')
    if not isinstance(rows, list):
        raise ValueError('Flickr did not return its public photo feed')
    items = [_item(row.get('link'), row.get('link'), _plain(row.get('description')),
                   title=row.get('title'), author=row.get('author'),
                   created_at=row.get('published'), date_taken=row.get('date_taken')) for row in rows[:limit]]
    return endpoint, items, 'public_feed'


def _deviantart(url, parsed, get):
    if parsed.hostname != 'sta.sh' and not re.fullmatch(r'/[^/]+/art/[^/]+', parsed.path.rstrip('/')):
        raise ValueError('Use a DeviantArt artwork URL')
    endpoint = 'https://backend.deviantart.com/oembed?' + urlencode({'url': url, 'format': 'json'})
    response = _json(get, endpoint)
    if not response.get('title') or not response.get('author_name'):
        raise ValueError('DeviantArt did not return artwork metadata')
    item = _item(url, url, title=response['title'], author=response['author_name'],
                 created_at=response.get('pubdate'), media_type=response.get('type'))
    return endpoint, [item], 'metadata_only'


def _authenticated(platform, url, parsed, limit, get):
    path = parsed.path.rstrip('/')
    if platform == 'pinterest' and re.fullmatch(r'/pin/\d+', path):
        endpoint = 'https://api.pinterest.com/v5/pins/' + path.rsplit('/', 1)[1]
    elif path != '/me':
        raise ValueError('This adapter reads the authorized account; use the documented /me target')
    elif platform == 'linkedin':
        endpoint = 'https://api.linkedin.com/v2/userinfo'
    elif platform == 'pinterest':
        endpoint = 'https://api.pinterest.com/v5/pins?' + urlencode({'page_size': min(limit, 100)})
    else:
        endpoint = 'https://graph.threads.com/v1.0/me/threads?' + urlencode({
            'fields': 'id,text,username,permalink,timestamp', 'limit': min(limit, 100)})
    response = _json(get, endpoint, _token(platform))
    if platform == 'linkedin':
        if not response.get('sub') or not response.get('name'):
            raise ValueError('LinkedIn did not return a member profile')
        items = [_item(response['sub'], url, title=response['name'], author=response['name'])]
        status = 'metadata_only'
    elif platform == 'pinterest':
        rows = response.get('items') if path == '/me' else [response]
        if not isinstance(rows, list):
            raise ValueError('Pinterest did not return a Pin list')
        if path != '/me' and str(response.get('id')) != path.rsplit('/', 1)[1]:
            raise ValueError('Returned Pin does not match the requested ID')
        items = [_item(row.get('id'), 'https://www.pinterest.com/pin/' + str(row.get('id')) + '/',
                       row.get('description') or '', title=row.get('title'),
                       author=(row.get('board_owner') or {}).get('username'), created_at=row.get('created_at'))
                 for row in rows[:limit]]
        status = 'authenticated_api'
    else:
        rows = response.get('data')
        if not isinstance(rows, list):
            raise ValueError('Threads did not return a post list')
        items = [_item(row.get('id'), row.get('permalink'), row.get('text') or '',
                       author=row.get('username'), created_at=row.get('timestamp')) for row in rows[:limit]]
        status = 'authenticated_api'
    return endpoint, items, status


def fetch(platform, url, limit, get):
    if platform not in PLATFORMS or not isinstance(limit, int) or limit < 1:
        raise ValueError('Unknown social platform or invalid limit')
    parsed = _url(url)
    # Federated platforms accept custom instances selected explicitly. Central
    # service adapters must never send a token to a caller-controlled origin.
    if platform not in FEDERATED + ('misskey',) and not _domain(parsed.hostname.lower(), PLATFORMS[platform]['domains']):
        raise ValueError('Target hostname does not match the selected platform')
    if platform in FEDERATED:
        source, items, status = _federated(platform, parsed, limit, get)
    elif platform == 'misskey':
        source, items, status = _misskey(parsed, limit, get)
    elif platform == 'tiktok':
        source, items, status = _tiktok(url, parsed, get)
    elif platform == 'flickr':
        source, items, status = _flickr(parsed, limit, get)
    elif platform == 'deviantart':
        source, items, status = _deviantart(url, parsed, get)
    else:
        source, items, status = _authenticated(platform, url, parsed, limit, get)
    if not items:
        raise ValueError('No accessible social records returned; empty content is not a successful capture')
    text = '\n\n'.join(item['text'] for item in items if item['text'])
    return {'platform': platform, 'family': 'social', 'type': 'social_records',
            'url': url, 'source_url': source, 'items': items, 'total_items': len(items),
            'text': text, 'content': text, 'extraction_status': status,
            'coverage': PLATFORMS[platform]['coverage']}
