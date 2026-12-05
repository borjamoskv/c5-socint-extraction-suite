"""Feed semantics, provider routing and CLI integration, without network."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import core, feeds

RSS = '''<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"
 xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>Publication</title>
 <item><guid>post-1</guid><link>https://example.org/post</link><title>First post</title>
 <dc:creator>Author</dc:creator><pubDate>Fri, 04 Dec 2026 12:00:00 GMT</pubDate>
 <description>Excerpt</description><content:encoded><![CDATA[<p>First &amp; second</p><script>hidden</script><p>Last</p>]]></content:encoded></item>
 <item><guid>post-2</guid><link>/second</link><title>Second</title><description>Summary only</description></item>
 </channel></rss>'''
ATOM = '''<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom publication</title>
 <author><name>Feed author</name></author><entry><id>urn:post:1</id><title>Atom post</title>
 <link rel="self" href="https://example.org/api/1"/><link href="https://example.org/post"/>
 <updated>2026-12-05T00:00:00Z</updated><content type="html">&lt;p&gt;Some &amp;amp; text&lt;/p&gt;</content></entry></feed>'''


class BlogFeedTests(unittest.TestCase):
    def test_ten_publication_routes(self):
        targets = {
            'wordpress': ('https://wordpress.org/news/', 'https://wordpress.org/news/feed/'),
            'ghost': ('https://ghost.org/changelog/', 'https://ghost.org/changelog/rss/'),
            'medium': ('https://medium.com/@medium', 'https://medium.com/feed/@medium'),
            'devto': ('https://dev.to', 'https://dev.to/feed'),
            'blogger': ('https://blogger.googleblog.com', 'https://blogger.googleblog.com/feeds/posts/default?alt=rss'),
            'livejournal': ('https://example.livejournal.com', 'https://example.livejournal.com/data/rss'),
            'dreamwidth': ('https://example.dreamwidth.org', 'https://example.dreamwidth.org/data/rss'),
            'writeas': ('https://write.as/blog', 'https://write.as/blog/feed/'),
            'bearblog': ('https://herman.bearblog.dev', 'https://herman.bearblog.dev/feed/'),
            'tumblr': ('https://engineering.tumblr.com', 'https://engineering.tumblr.com/rss/'),
        }
        self.assertEqual(set(targets), set(feeds.BLOG_PLATFORMS))
        for platform, (url, expected) in targets.items():
            with self.subTest(platform=platform):
                self.assertEqual(feeds.feed_url(platform, url), expected)
                self.assertEqual(feeds.detect_blog_platform(url), platform)

    def test_explicit_feed_retains_filters(self):
        for url in ('https://custom.example/feed/?q=topic&type=rss',
                    'https://custom.example/feeds/posts/default?alt=rss'):
            self.assertEqual(feeds.feed_url('blogger', url), url)
        self.assertEqual(feeds.feed_url('medium', 'https://author.medium.com'), 'https://author.medium.com/feed')
        self.assertEqual(feeds.feed_url('devto', 'https://dev.to/t/python'), 'https://dev.to/feed/tag/python')

    def test_host_spoofing_credentials_and_invalid_schemes(self):
        self.assertIsNone(feeds.detect_blog_platform('https://medium.com.evil.example/@someone'))
        self.assertIsNone(feeds.detect_blog_platform('https://example.org/?url=https://medium.com'))
        for url in ('file:///etc/hosts', 'https://user:password@example.org', 'not-a-url'):
            with self.assertRaises(ValueError):
                feeds.feed_url('wordpress', url)

    def test_rss_content_namespaces_dates_relative_links_and_limit(self):
        title, posts, fmt = feeds.parse_feed(RSS, 'https://example.org/feed', 1)
        self.assertEqual((title, fmt, len(posts)), ('Publication', 'rss2', 1))
        post = posts[0]
        self.assertEqual(post['id'], 'post-1')
        self.assertEqual(post['author'], 'Author')
        self.assertEqual(post['created_at'], 'Fri, 04 Dec 2026 12:00:00 GMT')
        self.assertIn('First & second', post['text'])
        self.assertNotIn('hidden', post['text'])
        self.assertNotIn('Excerpt', post['text'])
        self.assertEqual(post['content_scope'], 'feed_content')
        _, posts, _ = feeds.parse_feed(RSS, 'https://example.org/feed', 10)
        self.assertEqual(posts[1]['url'], 'https://example.org/second')
        self.assertEqual(posts[1]['content_scope'], 'feed_description')
        self.assertIsNone(posts[1]['author'])

    def test_atom_alternate_link_and_inherited_author(self):
        _, posts, fmt = feeds.parse_feed(ATOM, 'https://example.org/feed', 3)
        self.assertEqual(fmt, 'atom')
        self.assertEqual(posts[0]['author'], 'Feed author')
        self.assertEqual(posts[0]['text'], 'Some & text')
        self.assertEqual(posts[0]['url'], 'https://example.org/post')
        self.assertEqual(posts[0]['created_at'], '2026-12-05T00:00:00Z')

    def test_atom_xhtml_removes_scripts_and_preserves_paragraphs(self):
        body = ATOM.replace('<content type="html">&lt;p&gt;Some &amp;amp; text&lt;/p&gt;</content>',
                            '<content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml"><p>First</p><script>hidden</script><p>Second</p></div></content>')
        _, posts, _ = feeds.parse_feed(body, 'https://example.org/feed', 3)
        self.assertNotIn('hidden', posts[0]['text'])
        self.assertIn('First\n', posts[0]['text'])
        self.assertIn('Second', posts[0]['text'])

    def test_markdown_and_html_exports_contain_feed_evidence(self):
        data = feeds.fetch_blog('ghost', 'https://example.org', 1, lambda url: (200, RSS, {}))
        markdown = core.generate_markdown_report(data)
        self.assertIn('    First post', markdown)
        self.assertIn('Author: Author', markdown)
        self.assertIn('feed_content', markdown)
        self.assertIn('First &amp; second', core.generate_html_report(data))

    def test_empty_html_invalid_and_entity_documents_fail(self):
        for body in ('<html>Login</html>', '<rss><channel/></rss>', '<rss>',
                     '<!DOCTYPE rss [<!ENTITY x "bad">]><rss/>'):
            with self.subTest(body=body), self.assertRaises((ValueError, feeds.ET.ParseError)):
                feeds.parse_feed(body, 'https://example.org/feed', 3)

    def test_duplicate_entries_and_unsafe_links_are_excluded(self):
        body = RSS.replace('</channel>', RSS[RSS.index('<item>'):RSS.index('</item>') + 7] + '</channel>')
        _, posts, _ = feeds.parse_feed(body, 'https://example.org/feed', 10)
        self.assertEqual(len(posts), 2)
        body = RSS.replace('https://example.org/post', 'javascript:alert(1)')
        _, posts, _ = feeds.parse_feed(body, 'https://example.org/feed', 10)
        self.assertEqual([p['id'] for p in posts], ['post-2'])

    def test_feed_failures_propagate(self):
        with patch.object(core, 'http_get', side_effect=core.RateLimitError('429')) as get:
            with self.assertRaises(core.RateLimitError):
                feeds.fetch_blog('ghost', 'https://example.org', 3, get)
        self.assertEqual(get.call_count, 1)

    def test_cli_seals_real_normalized_posts_for_every_new_platform(self):
        for platform in feeds.BLOG_PLATFORMS:
            with self.subTest(platform=platform):
                output, err = io.StringIO(), io.StringIO()
                target = 'https://dev.to/feed' if platform == 'devto' else 'https://example.org/feed/'
                with patch.object(core, 'http_get', return_value=(200, RSS, {})), contextlib.redirect_stdout(output), contextlib.redirect_stderr(err):
                    code = core.main(['--platform', platform, '--url', target, '--format', 'json', '--limit', '1'])
                self.assertEqual(code, 0, err.getvalue())
                data = json.loads(output.getvalue())
                self.assertEqual(data['platform'], platform)
                self.assertEqual(len(data['posts']), 1)
                self.assertTrue(core.verify_merkle_seal(data))

    def test_cli_auto_detects_medium_before_mastodon(self):
        output = io.StringIO()
        with patch.object(core, 'http_get', return_value=(200, RSS, {})), contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(core.main(['--url', 'https://medium.com/@medium', '--format', 'json']), 0)
        self.assertEqual(json.loads(output.getvalue())['platform'], 'medium')


if __name__ == '__main__':
    unittest.main()
