"""Read public video metadata from ten independent providers.

No adapter downloads video/audio or represents descriptions as transcripts.
"""
import json
import re
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

from .feeds import _plain


def _entry(name, domains, example, docs, coverage='Public video metadata only; no transcript or media download.'):
    return {'name': name, 'family': 'video', 'domains': domains,
            'example_url': example, 'docs_url': docs, 'access': 'public', 'coverage': coverage}


PLATFORMS = {
    'vimeo': _entry('Vimeo', ['vimeo.com', 'player.vimeo.com'],
                    'https://vimeo.com/76979871', 'https://developer.vimeo.com/api/oembed/videos'),
    'dailymotion': _entry('Dailymotion', ['dailymotion.com', 'dai.ly'],
                          'https://www.dailymotion.com/video/x84qh53',
                          'https://developers.dailymotion.com/v0/reference/migration-guide-new-embed-endpoint'),
    'peertube': _entry('PeerTube', ['framatube.org', 'tube.tchncs.de'],
                       'https://framatube.org/w/9yYT9axUFap2FiT2QKL73Z',
                       'https://docs.joinpeertube.org/api-rest-reference.html'),
    'odysee': _entry('Odysee', ['odysee.com'],
                     'https://odysee.com/odysee:7a416c44a6888d94fe045241bbac055c726332aa',
                     'https://oembed.com/providers.json'),
    'rumble': _entry('Rumble', ['rumble.com'], 'https://rumble.com/embed/v2g83rt/',
                     'https://oembed.com/providers.json'),
    'bilibili': _entry('Bilibili', ['bilibili.com'],
                       'https://www.bilibili.com/video/BV1gk4y1w7vn',
                       'https://api.bilibili.com/x/web-interface/view?bvid=BV1gk4y1w7vn',
                       'Observed public web metadata endpoint; not a documented stable developer API. No transcript.'),
    'coub': _entry('Coub', ['coub.com'], 'https://coub.com/view/341gml',
                   'https://oembed.com/providers.json'),
    'streamable': _entry('Streamable', ['streamable.com'], 'https://streamable.com/hn8hq',
                         'https://streamable-support.zendesk.com/hc/en-us/articles/35415672400916-API-Documentation'),
    'internetarchive': _entry('Internet Archive', ['archive.org'],
                              'https://archive.org/details/BigBuckBunny_328',
                              'https://archive.org/developers/md-read.html',
                              'Metadata of items classified as movies; no media download or transcript.'),
    'ted': _entry('TED', ['ted.com'],
                  'https://www.ted.com/talks/ken_robinson_do_schools_kill_creativity',
                  'https://oembed.com/providers.json'),
}

OEMBED = {
    'vimeo': 'https://vimeo.com/api/oembed.json',
    'odysee': 'https://odysee.com/$/oembed',
    'rumble': 'https://rumble.com/api/Media/oembed.json',
    'coub': 'https://coub.com/api/oembed.json',
    'streamable': 'https://api.streamable.com/oembed.json',
    'ted': 'https://www.ted.com/services/v1/oembed.json',
}


def detect(url):
    host = (urlsplit(url).hostname or '').lower()
    for slug, spec in PLATFORMS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in spec['domains']):
            return slug
    return None


def _target(platform, url):
    if platform not in PLATFORMS:
        raise ValueError('Unknown video platform')
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('A public HTTP(S) video URL without credentials is required')
    if platform != 'peertube' and detect(url) != platform:
        raise ValueError('Video URL host does not match the selected platform')
    path = parsed.path.rstrip('/')
    patterns = {
        'vimeo': r'/(?:.*?/)?(?:video/)?(\d+)',
        'dailymotion': r'/(?:video/)?([a-zA-Z0-9]+)',
        'peertube': r'/(?:w|videos/watch)/([a-zA-Z0-9-]+)',
        'odysee': r'/(?!\$)([^?#]+)',
        'rumble': r'/(?:embed/)?([a-zA-Z0-9][a-zA-Z0-9_.-]*)',
        'bilibili': r'/video/(BV[a-zA-Z0-9]{10}|av\d+)',
        'coub': r'/(?:view|embed)/([a-zA-Z0-9]+)',
        'streamable': r'/(?:[eo]/)?([a-zA-Z0-9]+)',
        'internetarchive': r'/details/([a-zA-Z0-9_.-]+)',
        'ted': r'/talks/([a-zA-Z0-9_-]+)',
    }
    match = re.fullmatch(patterns[platform], path)
    if not match:
        raise ValueError('Expected an individual video URL for ' + platform)
    # Query strings, tracking and fragments are not sent to metadata endpoints.
    return parsed, match.group(1), urlunsplit(parsed._replace(query='', fragment=''))


def _json(get, url):
    status, body, _ = get(url, timeout=12, max_retries=0)
    if status < 200 or status >= 300:
        raise RuntimeError('Video metadata endpoint returned HTTP ' + str(status))
    data = json.loads(body)
    if not isinstance(data, dict) or data.get('error') or data.get('error_description'):
        raise ValueError('Invalid or unavailable video metadata')
    return data


def _text(value):
    if isinstance(value, list):
        value = '\n'.join(part for part in value if isinstance(part, str))
    return _plain(value) if isinstance(value, str) else ''


def _item(identifier, url, title, description='', author=None, created_at=None, **extra):
    title = _text(title)
    if not identifier or not title:
        raise ValueError('Video metadata has no identifier or title')
    if not isinstance(url, str) or urlsplit(url).scheme not in ('https', 'http'):
        raise ValueError('Video metadata has no public URL')
    return dict(id=str(identifier), url=url, title=title, text=_text(description),
                author=_text(author) or None, created_at=created_at,
                content_scope='video_metadata', **extra)


def fetch(platform, url, limit, get):
    """Fetch one video item; limit is validated for the common family interface."""
    if limit < 1:
        raise ValueError('Video limit must be positive')
    parsed, identifier, canonical = _target(platform, url)
    if platform in OEMBED:
        source = OEMBED[platform] + '?' + urlencode({'url': canonical, 'format': 'json'})
        data = _json(get, source)
        if data.get('type') != 'video':
            raise ValueError('oEmbed response is not a video')
        item = _item(data.get('video_id') or identifier, canonical, data.get('title'),
                     data.get('description'), data.get('author_name'), data.get('upload_date'),
                     duration=data.get('duration'), thumbnail_url=data.get('thumbnail_url'))
    elif platform == 'dailymotion':
        source = 'https://api.dailymotion.com/video/' + quote(identifier, safe='') + '?' + urlencode({
            'fields': 'id,title,description,owner.screenname,created_time,duration,views_total'})
        data = _json(get, source)
        if str(data.get('id')) != identifier:
            raise ValueError('Dailymotion returned a different video')
        item = _item(data.get('id'), 'https://www.dailymotion.com/video/' + identifier,
                     data.get('title'), data.get('description'), data.get('owner.screenname'),
                     data.get('created_time'), duration=data.get('duration'), views=data.get('views_total'))
    elif platform == 'peertube':
        source = urlunsplit(parsed._replace(path='/api/v1/videos/' + quote(identifier, safe=''), query='', fragment=''))
        data = _json(get, source)
        if identifier not in (str(data.get('id')), data.get('uuid'), data.get('shortUUID')):
            raise ValueError('PeerTube returned a different video')
        account = data.get('account') or {}
        item = _item(data.get('uuid') or data.get('id'), data.get('url') or canonical,
                     data.get('name'), data.get('description'), account.get('displayName') or account.get('name'),
                     data.get('publishedAt'), duration=data.get('duration'), views=data.get('views'),
                     likes=data.get('likes'), dislikes=data.get('dislikes'))
    elif platform == 'bilibili':
        key, value = ('bvid', identifier) if identifier.startswith('BV') else ('aid', identifier[2:])
        source = 'https://api.bilibili.com/x/web-interface/view?' + urlencode({key: value})
        data = _json(get, source)
        if data.get('code') != 0 or not isinstance(data.get('data'), dict):
            raise ValueError('Bilibili API returned error code ' + str(data.get('code')))
        video = data['data']
        if str(video.get(key)) != value:
            raise ValueError('Bilibili returned a different video')
        item = _item(video.get('bvid') or identifier, canonical, video.get('title'),
                     video.get('desc'), (video.get('owner') or {}).get('name'), video.get('pubdate'),
                     duration=video.get('duration'), metrics=video.get('stat') or {})
    else:  # Internet Archive
        source = 'https://archive.org/metadata/' + quote(identifier, safe='')
        data = _json(get, source)
        metadata = data.get('metadata') or {}
        if metadata.get('mediatype') != 'movies':
            raise ValueError('Internet Archive item is not a movie')
        if metadata.get('identifier') != identifier:
            raise ValueError('Internet Archive returned a different item')
        item = _item(identifier, canonical, metadata.get('title'), metadata.get('description'),
                     metadata.get('creator'), metadata.get('date'), license_url=metadata.get('licenseurl'))
    text = item['title'] + ('\n' + item['text'] if item['text'] else '')
    return {'platform': platform, 'family': 'video', 'type': 'video', 'url': canonical,
            'source_url': source, 'items': [item], 'title': item['title'],
            'text': text, 'content': text, 'extraction_status': 'metadata_only',
            'transcript': '', 'transcript_status': 'not_requested',
            'coverage': PLATFORMS[platform]['coverage']}
