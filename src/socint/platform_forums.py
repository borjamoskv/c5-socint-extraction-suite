"""Read-only forum integrations with bounded, source-attributed output."""
import json
import re
from urllib.parse import parse_qs, unquote, urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

from .feeds import _plain, _public_link, parse_feed


def _spec(name, domains, example, docs, coverage, **extra):
    return dict(name=name, family='forums', domains=domains, example_url=example,
                docs_url=docs, access='public', coverage=coverage, **extra)


PLATFORMS = {
    'discourse': _spec('Discourse', ['meta.discourse.org'], 'https://meta.discourse.org/',
                      'https://docs.discourse.org/', 'Public topic listings or the returned page of topic posts.'),
    'lemmy': _spec('Lemmy', ['lemmy.world'], 'https://lemmy.world/c/technology',
                  'https://join-lemmy.org/api/', 'Public Lemmy v3 posts and supplied metrics, not all comments.'),
    'stackexchange': _spec('Stack Exchange', ['stackoverflow.com', 'stackexchange.com', 'superuser.com', 'serverfault.com', 'askubuntu.com', 'mathoverflow.net'],
                          'https://stackoverflow.com/questions/tagged/python',
                          'https://api.stackexchange.com/docs/questions', 'Public questions and bodies; no answer or comment expansion.'),
    'lobsters': _spec('Lobsters', ['lobste.rs'], 'https://lobste.rs/newest',
                     'https://lobste.rs/about', 'Public story listings and descriptions; no comment expansion.'),
    'slashdot': _spec('Slashdot', ['slashdot.org'], 'https://slashdot.org/',
                     'https://slashdot.org/faq/feeds.shtml', 'Publisher-provided RSS 1.0 story descriptions, not comment bodies.', minimum_interval_seconds=1800),
    '4chan': _spec('4chan', ['boards.4chan.org', 'boards.4channel.org'], 'https://boards.4chan.org/sci/',
                  'https://github.com/4chan/4chan-API', 'Public board opening posts or bounded thread posts; no media download.', minimum_interval_seconds=1),
    'nodebb': _spec('NodeBB', ['community.nodebb.org'], 'https://community.nodebb.org/recent',
                   'https://docs.nodebb.org/api/read/', 'Public topic listings with attributed latest-reply excerpts, or bounded topic posts.'),
    'flarum': _spec('Flarum', ['discuss.flarum.org'], 'https://discuss.flarum.org/',
                   'https://docs.flarum.org/rest-api/', 'Public discussions with included first-post content and authors.'),
    'tildes': _spec('Tildes', ['tildes.net'], 'https://tildes.net/',
                   'https://tildes.net/topics.atom', 'Public Atom topic entries; feed excerpts may omit content and comments.'),
    'lesswrong': _spec('LessWrong', ['lesswrong.com'], 'https://www.lesswrong.com/',
                      'https://www.lesswrong.com/posts/dzF8vSdDtmWjCBBDr/secrets-of-the-lesswrong-rss-feed',
                      'Public community posts from RSS; comments and full historical backfill are not fetched.'),
}


def detect(url):
    host = (urlsplit(url).hostname or '').lower()
    for platform, spec in PLATFORMS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in spec['domains']):
            return platform
    return None


def _target(platform, url):
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('A public HTTP(S) URL without credentials is required')
    if platform not in ('discourse', 'lemmy', 'nodebb', 'flarum') and detect(url) != platform:
        raise ValueError('Target hostname does not match the forum platform')
    return parsed, urlunsplit((parsed.scheme, parsed.netloc, '', '', ''))


def _json(get, source):
    _, body, _ = get(source)
    data = json.loads(body)
    if isinstance(data, dict):
        if data.get('errors') or data.get('error') or data.get('error_id'):
            raise RuntimeError('Forum API returned an error: ' + str(data.get('error_name') or data.get('error') or data.get('errors')))
        if data.get('backoff'):
            raise RuntimeError('Forum API requested backoff: ' + str(data['backoff']))
    return data


def _item(identifier, url, title='', text='', author=None, created_at=None, **extra):
    return dict(id=str(identifier) if identifier is not None else None, url=url,
                title=_plain(title), text=_plain(text), author=author,
                created_at=created_at, **extra)


def _discourse(url, limit, get):
    parsed, base = _target('discourse', url)
    topic = re.fullmatch(r'/t/(?:(\d+)(?:/\d+)?|[^/]+/(\d+)(?:/\d+)?)(?:\.json)?/?', parsed.path)
    if topic:
        source = base + '/t/' + (topic.group(1) or topic.group(2)) + '.json'
        data = _json(get, source)
        items = [_item(p.get('id'), base + '/t/' + str(data.get('id')) + '/' + str(p.get('post_number')),
                       data.get('title'), p.get('cooked'), p.get('username'), p.get('created_at'),
                       post_number=p.get('post_number'), content_scope='post_body')
                 for p in data.get('post_stream', {}).get('posts', [])[:limit]]
    else:
        if parsed.path.rstrip('/') not in ('', '/latest', '/latest.json'):
            raise ValueError('Use a Discourse forum root, latest listing, or topic URL')
        source = base + '/latest.json?' + urlencode({'per_page': limit})
        data = _json(get, source)
        users = {u['id']: u.get('username') for u in data.get('users', []) if u.get('id') is not None}
        items = []
        for topic in data.get('topic_list', {}).get('topics', [])[:limit]:
            # The first listed poster is not necessarily the topic creator.
            creator = next((p for p in topic.get('posters', []) if 'Original Poster' in p.get('description', '')), {})
            items.append(_item(topic.get('id'), base + '/t/' + str(topic.get('id')),
                               topic.get('title'), topic.get('excerpt'), users.get(creator.get('user_id')),
                               topic.get('created_at'), posts_count=topic.get('posts_count'),
                               views=topic.get('views'), content_scope='topic_listing_excerpt'))
    return source, items, 'public_api'


def _lemmy(url, limit, get):
    parsed, base = _target('lemmy', url)
    post = re.fullmatch(r'/post/(\d+)/?', parsed.path)
    community = re.fullmatch(r'/c/([^/]+)/?', parsed.path)
    if post:
        source = base + '/api/v3/post?' + urlencode({'id': post.group(1)})
        data = _json(get, source)
        posts = [data['post_view']] if data.get('post_view') else []
    else:
        if parsed.path.rstrip('/') and not community:
            raise ValueError('Use a Lemmy instance, community, or post URL')
        params = dict(sort='New', limit=limit)
        if community:
            params['community_name'] = unquote(community.group(1))
        source = base + '/api/v3/post/list?' + urlencode(params)
        posts = _json(get, source).get('posts', [])
    items = []
    for view in posts[:limit]:
        post, creator, counts = view.get('post', {}), view.get('creator', {}), view.get('counts', {})
        if post.get('deleted') or post.get('removed'):
            continue
        items.append(_item(post.get('id'), post.get('ap_id') or base + '/post/' + str(post.get('id')),
                           post.get('name'), post.get('body'), creator.get('name'), post.get('published'),
                           linked_url=post.get('url'), score=counts.get('score'), comments=counts.get('comments'),
                           content_scope='post_body'))
    return source, items, 'public_api'


def _stackexchange(url, limit, get):
    parsed, _ = _target('stackexchange', url)
    host = parsed.hostname.removeprefix('www.')
    sites = {'stackoverflow.com': 'stackoverflow', 'superuser.com': 'superuser', 'serverfault.com': 'serverfault',
             'askubuntu.com': 'askubuntu', 'mathoverflow.net': 'mathoverflow', 'meta.stackoverflow.com': 'meta.stackoverflow'}
    site = sites.get(host)
    if site is None and host.endswith('.stackexchange.com'):
        site = host[:-len('.stackexchange.com')]
    if not site:
        raise ValueError('Use a specific Stack Exchange community URL')
    match = re.match(r'^/questions/(\d+)(?:/|$)', parsed.path)
    tagged = re.match(r'^/questions/tagged/([^/]+)/?$', parsed.path)
    route = '/questions/' + match.group(1) if match else '/questions'
    if parsed.path.rstrip('/') not in ('', '/questions') and not (match or tagged):
        raise ValueError('Use a community root, questions listing, tag, or question URL')
    params = dict(site=site, pagesize=limit, filter='withbody')
    if tagged:
        params['tagged'] = unquote(tagged.group(1))
    source = 'https://api.stackexchange.com/2.3' + route + '?' + urlencode(params)
    data = _json(get, source)
    items = [_item(p.get('question_id'), p.get('link'), p.get('title'), p.get('body'),
                   p.get('owner', {}).get('display_name'), p.get('creation_date'), score=p.get('score'),
                   answer_count=p.get('answer_count'), content_license=p.get('content_license'), content_scope='question_body')
             for p in data.get('items', [])[:limit]]
    return source, items, 'public_api'


def _lobsters(url, limit, get):
    parsed, _ = _target('lobsters', url)
    path = parsed.path.rstrip('/')
    if path not in ('', '/newest', '/newest.json', '/hottest', '/hottest.json'):
        raise ValueError('Use the Lobsters homepage, newest or hottest listing')
    route = 'newest' if path.startswith('/newest') else 'hottest'
    source = 'https://lobste.rs/' + route + '.json'
    data = _json(get, source)
    if not isinstance(data, list):
        raise ValueError('Lobsters did not return a story list')
    items = [_item(p.get('short_id'), p.get('comments_url') or p.get('short_id_url'), p.get('title'),
                   p.get('description'), p.get('submitter_user'), p.get('created_at'), linked_url=p.get('url'),
                   score=p.get('score'), comment_count=p.get('comment_count'), content_scope='story_description')
             for p in data[:limit]]
    return source, items, 'public_api'


def _slashdot(url, limit, get):
    parsed, _ = _target('slashdot', url)
    if parsed.hostname == 'rss.slashdot.org' and parsed.path.startswith('/Slashdot/'):
        source = urlunsplit(parsed._replace(fragment=''))
    elif parsed.path.rstrip('/') == '':
        source = 'https://rss.slashdot.org/Slashdot/slashdotMain'
    else:
        raise ValueError('Use the Slashdot homepage or a public rss.slashdot.org feed URL')
    _, body, _ = get(source)
    if len(body) > 5_000_000 or re.search(r'<!\s*(DOCTYPE|ENTITY)\b', body, re.I):
        raise ValueError('Invalid or oversized feed')
    root = ET.fromstring(body)
    if root.tag != '{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF':
        _, items, _ = parse_feed(body, source, limit)
        return source, items, 'public_feed'
    ns = {'r': 'http://purl.org/rss/1.0/', 'dc': 'http://purl.org/dc/elements/1.1/'}
    items = [_item(p.get('{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about') or p.findtext('r:link', namespaces=ns),
                   p.findtext('r:link', namespaces=ns), p.findtext('r:title', namespaces=ns),
                   p.findtext('r:description', namespaces=ns), p.findtext('dc:creator', namespaces=ns),
                   p.findtext('dc:date', namespaces=ns), content_scope='feed_description')
             for p in root.findall('r:item', ns)[:limit]]
    return source, items, 'public_feed'


def _fourchan(url, limit, get):
    parsed, _ = _target('4chan', url)
    match = re.fullmatch(r'/([a-z0-9]+)(?:/thread/(\d+)(?:/[^/]*)?)?/?', parsed.path)
    if not match:
        raise ValueError('Use a 4chan board or thread URL')
    board, tid = match.groups()
    source = 'https://a.4cdn.org/' + board + ('/thread/' + tid + '.json' if tid else '/1.json')
    data = _json(get, source)
    posts = data.get('posts', []) if tid else [t['posts'][0] for t in data.get('threads', []) if t.get('posts')]
    items = [_item(p.get('no'), 'https://boards.4chan.org/' + board + '/thread/' + str(tid or p.get('no')) + '#p' + str(p.get('no')),
                   p.get('sub'), p.get('com'), p.get('name'), p.get('time'), replies=p.get('replies'), content_scope='post_body')
             for p in posts[:limit]]
    return source, items, 'public_api'


def _nodebb(url, limit, get):
    parsed, base = _target('nodebb', url)
    topic = re.match(r'^/topic/(\d+)(?:/|$)', parsed.path)
    if topic:
        source = base + '/api/topic/' + topic.group(1)
        data = _json(get, source)
        items = [_item(p.get('pid'), base + '/post/' + str(p.get('pid')), data.get('title'),
                       p.get('content'), p.get('user', {}).get('username'), p.get('timestampISO'),
                       topic_id=data.get('tid'), content_scope='post_body') for p in data.get('posts', [])[:limit]]
    else:
        if parsed.path.rstrip('/') not in ('', '/recent'):
            raise ValueError('Use a NodeBB root, recent listing, or topic URL')
        source = base + '/api/recent'
        data = _json(get, source)
        items = []
        for topic in data.get('topics', [])[:limit]:
            excerpt = topic.get('teaser') or {}
            items.append(_item(excerpt.get('pid') if excerpt else topic.get('tid'),
                               base + '/topic/' + str(topic.get('slug') or topic.get('tid')),
                               topic.get('title'), excerpt.get('content'),
                               (excerpt if excerpt else topic).get('user', {}).get('username'),
                               (excerpt if excerpt else topic).get('timestampISO'),
                               topic_id=topic.get('tid'), topic_author=topic.get('user', {}).get('username'),
                               content_scope='latest_reply_excerpt' if excerpt else 'topic_metadata'))
    return source, items, 'public_api'


def _flarum(url, limit, get):
    parsed, base = _target('flarum', url)
    discussion = re.match(r'^/d/(\d+)(?:-|/|$)', parsed.path)
    if parsed.path.rstrip('/') and not discussion:
        raise ValueError('Use a Flarum forum root or discussion URL')
    route = '/api/discussions' + ('/' + discussion.group(1) if discussion else '')
    source = base + route + '?' + urlencode({'page[limit]': limit, 'include': 'user,firstPost'})
    data = _json(get, source)
    included = {(r.get('type'), r.get('id')): r.get('attributes', {}) for r in data.get('included', [])}
    records = [data.get('data')] if isinstance(data.get('data'), dict) else data.get('data', [])
    items = []
    for record in records[:limit]:
        attrs, rels = record.get('attributes', {}), record.get('relationships', {})
        user = rels.get('user', {}).get('data') or {}
        first = rels.get('firstPost', {}).get('data') or {}
        author = included.get((user.get('type'), user.get('id')), {}).get('username')
        first_post = included.get((first.get('type'), first.get('id')), {})
        body = first_post.get('contentHtml') or first_post.get('content') or attrs.get('firstPostExcerpt')
        items.append(_item(record.get('id'), base + '/d/' + str(attrs.get('slug') or record.get('id')),
                           attrs.get('title'), body, author, attrs.get('createdAt'),
                           comment_count=attrs.get('commentCount'),
                           content_scope='first_post' if first_post else 'first_post_excerpt'))
    return source, items, 'public_api'


def _feed(platform, url, limit, get):
    parsed, base = _target(platform, url)
    if platform == 'tildes':
        path = parsed.path.rstrip('/')
        if path.endswith('/topics.atom'):
            source = urlunsplit(parsed._replace(fragment=''))
        elif not path or re.fullmatch(r'/~[a-z0-9_.]+', path):
            source = base + path + '/topics.atom'
        else:
            raise ValueError('Use a Tildes homepage, group, or explicit Atom feed')
    else:
        if parsed.path.rstrip('/') not in ('', '/feed.xml'):
            raise ValueError('Use the LessWrong homepage or an explicit feed.xml URL')
        params = parse_qs(parsed.query)
        if any(k not in ('view', 'karmaThreshold') for k in params):
            raise ValueError('Only documented LessWrong view/karmaThreshold feed filters are supported')
        source = base + '/feed.xml' + ('?' + parsed.query if parsed.query else '')
    _, body, _ = get(source)
    _, items, _ = parse_feed(body, source, limit)
    return source, items, 'public_feed'


def fetch(platform, url, limit, get):
    if platform not in PLATFORMS:
        raise ValueError('Unknown forum platform')
    if not isinstance(limit, int) or limit < 1:
        raise ValueError('Forum limit must be positive')
    limit = min(limit, 100)
    handlers = {'discourse': _discourse, 'lemmy': _lemmy, 'stackexchange': _stackexchange,
                'lobsters': _lobsters, 'slashdot': _slashdot, '4chan': _fourchan,
                'nodebb': _nodebb, 'flarum': _flarum}
    if platform in handlers:
        source, items, status = handlers[platform](url, limit, get)
    else:
        source, items, status = _feed(platform, url, limit, get)
    valid, seen = [], set()
    for item in items:
        item['url'] = _public_link(item.get('url'), source)
        key = item.get('id') or item.get('url')
        if not key or not item['url'] or not (item.get('title') or item.get('text')) or key in seen:
            continue
        seen.add(key)
        valid.append(item)
    if not valid:
        raise ValueError('Forum response contains no usable public items')
    text = '\n\n'.join((p.get('title') or '') + '\n' + (p.get('text') or '') for p in valid)
    return dict(platform=platform, family='forums', type='forum_items', url=url, source_url=source,
                items=valid, total_items=len(valid), text=text, content=text,
                extraction_status=status, coverage=PLATFORMS[platform]['coverage'])
