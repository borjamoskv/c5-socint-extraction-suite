"""Public blog feeds: platform routing and RSS/Atom content normalization."""
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit, urlunsplit
import xml.etree.ElementTree as ET


BLOG_PLATFORMS = {
    'wordpress': ('wordpress.com', 'wordpress.org'),
    'ghost': ('ghost.io', 'ghost.org'),
    'medium': ('medium.com',),
    'devto': ('dev.to',),
    'blogger': ('blogspot.com', 'googleblog.com'),
    'livejournal': ('livejournal.com',),
    'dreamwidth': ('dreamwidth.org',),
    'writeas': ('write.as',),
    'bearblog': ('bearblog.dev',),
    'tumblr': ('tumblr.com',),
}
ATOM = '{http://www.w3.org/2005/Atom}'
DC = '{http://purl.org/dc/elements/1.1/}'
CONTENT = '{http://purl.org/rss/1.0/modules/content/}'


def detect_blog_platform(url):
    host = (urlsplit(url).hostname or '').lower()
    for platform, domains in BLOG_PLATFORMS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in domains):
            return platform
    return None


def feed_url(platform, url):
    """Accept a publication/archive URL or its explicit public feed URL."""
    if platform not in BLOG_PLATFORMS:
        raise ValueError('Unknown blog platform')
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('A public HTTP(S) URL without credentials is required')
    path = parsed.path.rstrip('/')
    # Explicit feeds retain their query (tag filters and RSS/Atom selection).
    if re.search(r'/(?:feed|rss|atom)(?:/|$)', path) or '/feeds/posts/' in path:
        return urlunsplit(parsed._replace(fragment=''))
    query = parsed.query
    if platform == 'medium':
        path = '/feed' + path if parsed.hostname in ('medium.com', 'www.medium.com') else path + '/feed'
    elif platform == 'devto':
        if parsed.hostname not in ('dev.to', 'www.dev.to'):
            raise ValueError('DEV targets must use dev.to')
        if path.startswith('/t/'):
            path = '/feed/tag/' + path[3:]
        elif path.count('/') <= 1:
            path = '/feed' + path
        else:
            raise ValueError('Use a DEV profile, tag, or explicit feed URL')
    elif platform == 'blogger':
        path = '/feeds/posts/default'
        query = 'alt=rss'
    elif platform in ('livejournal', 'dreamwidth'):
        path = '/data/rss'
    elif platform in ('ghost', 'tumblr'):
        path += '/rss/'
    else:
        path += '/feed/'
    return urlunsplit(parsed._replace(path=path, query=query, fragment=''))


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.rsplit(':', 1)[-1]
        if tag in ('script', 'style'):
            self.hidden += 1
        elif tag in ('p', 'div', 'br', 'li', 'blockquote') and not self.hidden:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        tag = tag.rsplit(':', 1)[-1]
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ('p', 'div', 'li', 'blockquote') and not self.hidden:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _plain(value):
    parser = _Text()
    parser.feed(value or '')
    return re.sub(r'\n[ \t\n]+', '\n\n', ''.join(parser.parts)).strip()


def _atom_text(node):
    if node is None:
        return ''
    if node.get('type') == 'xhtml':
        return _plain(ET.tostring(node, encoding='unicode'))
    value = ''.join(node.itertext())
    return _plain(value) if node.get('type') == 'html' else value.strip()


def _public_link(url, base):
    resolved = urljoin(base, url or '') if url else None
    if resolved:
        parsed = urlsplit(resolved)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            return None
    return resolved


def parse_feed(body, source_url, limit):
    if limit < 1:
        raise ValueError('Feed limit must be positive')
    if len(body) > 5_000_000 or re.search(r'<!\s*(?:DOCTYPE|ENTITY)\b', body, re.I):
        raise ValueError('Oversized feeds and XML declarations for external entities are not accepted')
    root = ET.fromstring(body)
    if root.tag == 'rss':
        title = _plain(root.findtext('channel/title'))
        entries = root.findall('channel/item')
        source_format = 'rss2'
    elif root.tag == ATOM + 'feed':
        title = _atom_text(root.find(ATOM + 'title'))
        entries = root.findall(ATOM + 'entry')
        source_format = 'atom'
    else:
        raise ValueError('Response is not an RSS 2.0 or Atom feed')
    posts = []
    seen = set()
    for entry in entries:
        if source_format == 'rss2':
            content = entry.findtext(CONTENT + 'encoded')
            raw = content if content is not None else entry.findtext('description', '')
            post = {
                'id': entry.findtext('guid'), 'url': entry.findtext('link'),
                'title': _plain(entry.findtext('title')),
                'author': entry.findtext(DC + 'creator') or entry.findtext('author'),
                'created_at': entry.findtext('pubDate') or entry.findtext(DC + 'date'),
                'text': _plain(raw), 'content_scope': 'feed_content' if content is not None else 'feed_description',
            }
        else:
            content = entry.find(ATOM + 'content')
            summary = entry.find(ATOM + 'summary')
            link = next((node.get('href') for node in entry.findall(ATOM + 'link')
                         if node.get('rel', 'alternate') == 'alternate'), None)
            post = {
                'id': entry.findtext(ATOM + 'id'), 'url': link,
                'title': _atom_text(entry.find(ATOM + 'title')),
                'author': entry.findtext(ATOM + 'author/' + ATOM + 'name') or root.findtext(ATOM + 'author/' + ATOM + 'name'),
                'created_at': entry.findtext(ATOM + 'published') or entry.findtext(ATOM + 'updated'),
                'text': _atom_text(content if content is not None else summary),
                'content_scope': 'feed_content' if content is not None else 'feed_summary',
            }
        post['url'] = _public_link(post['url'], source_url)
        key = post['id'] or post['url']
        if not key or not post['url'] or not (post['title'] or post['text']) or key in seen:
            continue
        seen.add(key)
        posts.append(post)
        if len(posts) >= limit:
            break
    if not posts:
        raise ValueError('Feed contains no usable public entries')
    return title, posts, source_format


def fetch_blog(platform, url, limit, get):
    source_url = feed_url(platform, url)
    _, body, _ = get(source_url)
    title, posts, source_format = parse_feed(body, source_url, limit)
    text = '\n\n'.join(post['title'] + '\n' + post['text'] for post in posts)
    return {'platform': platform, 'family': 'blogs', 'type': 'publication',
            'url': url, 'source_url': source_url, 'source_format': source_format,
            'title': title, 'posts': posts, 'total_posts': len(posts),
            'text': text, 'content': text, 'extraction_status': 'public_feed',
            'coverage': 'Publisher-provided feed entries; may contain excerpts. No comments or private posts.'}
