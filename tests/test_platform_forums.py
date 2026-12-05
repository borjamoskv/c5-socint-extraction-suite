"""Deterministic regressions for source attribution and forum response formats."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_forums as forums


def getter(payload):
    return lambda url, **kwargs: (200, json.dumps(payload) if not isinstance(payload, str) else payload, {})


class ForumTests(unittest.TestCase):
    def test_exactly_ten_distinct_forum_integrations(self):
        self.assertEqual(len(forums.PLATFORMS), 10)
        self.assertEqual(len({s['name'] for s in forums.PLATFORMS.values()}), 10)
        for key, spec in forums.PLATFORMS.items():
            self.assertEqual(spec['family'], 'forums')
            self.assertEqual(forums.detect(spec['example_url']), key)
        self.assertIsNone(forums.detect('https://lobste.rs.evil.example/newest'))

    def test_discourse_poster_order_does_not_change_author(self):
        data = {'users': [{'id': 1, 'username': 'Latest'}, {'id': 2, 'username': 'Creator'}],
                'topic_list': {'topics': [{'id': 7, 'title': 'Topic', 'excerpt': '<p>Text</p>',
                    'created_at': '2026-01-01', 'posters': [
                        {'user_id': 1, 'description': 'Most Recent Poster'},
                        {'user_id': 2, 'description': 'Original Poster'}]}]}}
        result = forums.fetch('discourse', 'https://forum.example/', 1, getter(data))
        self.assertEqual(result['items'][0]['author'], 'Creator')
        self.assertEqual(result['items'][0]['text'], 'Text')
        self.assertEqual(result['items'][0]['content_scope'], 'topic_listing_excerpt')

    def test_discourse_numeric_topic_and_post_number_are_not_confused(self):
        data = {'id': 123, 'title': 'Topic', 'post_stream': {'posts': [
            {'id': 456, 'post_number': 4, 'cooked': 'Fourth', 'username': 'Poster'}]}}
        for path in ('/t/123/4', '/t/a-slug/123/4', '/t/123.json', '/t/a-slug/123'):
            called = []
            def get(url):
                called.append(url)
                return getter(data)(url)
            item = forums.fetch('discourse', 'https://forum.example' + path, 1, get)['items'][0]
            self.assertEqual(called, ['https://forum.example/t/123.json'])
            self.assertEqual(item['id'], '456')
            self.assertEqual(item['url'], 'https://forum.example/t/123/4')

    def test_lemmy_preserves_zero_metrics_and_markdown(self):
        data = {'posts': [{'post': {'id': 3, 'name': 'A post', 'body': 'Some text',
                                   'ap_id': 'https://example.org/post/3', 'published': '2026-01-01'},
                           'creator': {'name': 'Writer'}, 'counts': {'score': 0, 'comments': 0}}]}
        item = forums.fetch('lemmy', 'https://example.org/c/technology', 1, getter(data))['items'][0]
        self.assertEqual(item['score'], 0)
        self.assertEqual(item['comments'], 0)
        self.assertEqual(item['author'], 'Writer')

    def test_stackexchange_tag_queries_and_body(self):
        payload = {'items': [{'question_id': 42, 'link': 'https://stackoverflow.com/questions/42',
                              'title': 'A &amp; B', 'body': '<p>Body</p>', 'score': 0,
                              'creation_date': 100, 'owner': {'display_name': 'Author'}}]}
        result = forums.fetch('stackexchange', 'https://stackoverflow.com/questions/tagged/python%3Blist', 3, getter(payload))
        self.assertIn('tagged=python%3Blist', result['source_url'])
        self.assertEqual(result['items'][0]['title'], 'A & B')
        self.assertEqual(result['items'][0]['text'], 'Body')
        with self.assertRaises(RuntimeError):
            forums.fetch('stackexchange', 'https://stackoverflow.com/', 3, getter({'backoff': 20, 'items': payload['items']}))

    def test_lobsters_retains_discussion_and_linked_article_separately(self):
        payload = [{'short_id': 'abc', 'title': 'A story', 'comments_url': 'https://lobste.rs/s/abc/story',
                    'url': 'https://example.org/article', 'submitter_user': 'Author', 'description': 'Discussion', 'score': 0}]
        item = forums.fetch('lobsters', 'https://lobste.rs/newest', 1, getter(payload))['items'][0]
        self.assertEqual(item['url'], 'https://lobste.rs/s/abc/story')
        self.assertEqual(item['linked_url'], 'https://example.org/article')
        self.assertEqual(item['score'], 0)

    def test_slashdot_rss_one_preserves_creator_date_and_description(self):
        body = '''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/">
        <item rdf:about="https://slashdot.org/story/1"><title>A story</title><link>https://slashdot.org/story/1</link><description>&lt;p&gt;Excerpt&lt;/p&gt;</description><dc:creator>Author</dc:creator><dc:date>2026-01-01T00:00:00Z</dc:date></item></rdf:RDF>'''
        result = forums.fetch('slashdot', 'https://slashdot.org/', 1, getter(body))
        item = result['items'][0]
        self.assertEqual(item['author'], 'Author')
        self.assertEqual(item['text'], 'Excerpt')
        self.assertEqual(item['created_at'], '2026-01-01T00:00:00Z')
        self.assertEqual(forums.PLATFORMS['slashdot']['minimum_interval_seconds'], 1800)

    def test_4chan_thread_posts_keep_post_and_thread_identifiers(self):
        payload = {'posts': [{'no': 123, 'sub': 'Topic', 'com': 'Text', 'time': 100, 'name': 'Anon'},
                             {'no': 124, 'com': 'Reply', 'time': 101, 'name': 'Anon2'}]}
        result = forums.fetch('4chan', 'https://boards.4chan.org/sci/thread/123/topic', 1, getter(payload))
        self.assertEqual(len(result['items']), 1)
        self.assertEqual(result['items'][0]['url'], 'https://boards.4chan.org/sci/thread/123#p123')
        self.assertEqual(result['items'][0]['created_at'], 100)
        self.assertEqual(result['source_url'], 'https://a.4cdn.org/sci/thread/123.json')

    def test_nodebb_latest_reply_is_not_attributed_to_topic_creator(self):
        payload = {'topics': [{'tid': 7, 'title': 'Topic', 'slug': '7/topic', 'user': {'username': 'Creator'},
                              'teaser': {'pid': 9, 'content': 'Reply', 'user': {'username': 'ReplyAuthor'},
                                         'timestampISO': '2026-01-02'}}]}
        item = forums.fetch('nodebb', 'https://forum.example/recent', 1, getter(payload))['items'][0]
        self.assertEqual(item['id'], '9')
        self.assertEqual(item['topic_author'], 'Creator')
        self.assertEqual(item['author'], 'ReplyAuthor')
        self.assertEqual(item['content_scope'], 'latest_reply_excerpt')

    def test_flarum_joins_included_records_by_type_and_id(self):
        payload = {'data': [{'type': 'discussions', 'id': '5', 'attributes': {'title': 'Topic', 'slug': '5-topic'},
                            'relationships': {'user': {'data': {'type': 'users', 'id': '7'}},
                                              'firstPost': {'data': {'type': 'posts', 'id': '7'}}}}],
                   'included': [{'type': 'users', 'id': '7', 'attributes': {'username': 'Author'}},
                                {'type': 'posts', 'id': '7', 'attributes': {'contentHtml': '<p>Post</p>'}}]}
        item = forums.fetch('flarum', 'https://forum.example/', 1, getter(payload))['items'][0]
        self.assertEqual(item['author'], 'Author')
        self.assertEqual(item['text'], 'Post')
        self.assertEqual(item['url'], 'https://forum.example/d/5-topic')

    def test_tildes_and_lesswrong_feed_extraction(self):
        atom = '''<feed xmlns="http://www.w3.org/2005/Atom"><title>Topics</title><entry><id>urn:one</id><title>Topic</title><link href="https://tildes.net/~tech/one"/><summary>Excerpt</summary></entry></feed>'''
        rss = '''<rss version="2.0"><channel><title>Community</title><item><guid>one</guid><title>Topic</title><link>https://www.lesswrong.com/posts/one</link><description>Excerpt</description></item></channel></rss>'''
        for platform, body in [('tildes', atom), ('lesswrong', rss)]:
            result = forums.fetch(platform, forums.PLATFORMS[platform]['example_url'], 3, getter(body))
            self.assertEqual(len(result['items']), 1)
            self.assertEqual(result['items'][0]['text'], 'Excerpt')
            self.assertEqual(result['extraction_status'], 'public_feed')

    def test_empty_api_and_invalid_targets_fail_without_fabricated_items(self):
        for platform in ('discourse', 'lemmy', 'stackexchange', '4chan', 'nodebb', 'flarum'):
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                forums.fetch(platform, forums.PLATFORMS[platform]['example_url'], 3, getter({}))
        for url in ('file:///etc/hosts', 'https://name:secret@forum.example/'):
            with self.assertRaises(ValueError):
                forums.fetch('discourse', url, 3, getter({}))
        with self.assertRaises(ValueError):
            forums.fetch('lobsters', 'https://lobste.rs.evil.example/', 3, getter([]))

    def test_http_failure_is_not_replaced_by_a_different_source(self):
        called = []
        def get(url):
            called.append(url)
            raise RuntimeError('HTTP 429')
        with self.assertRaises(RuntimeError):
            forums.fetch('flarum', 'https://forum.example/', 3, get)
        self.assertEqual(len(called), 1)


if __name__ == '__main__':
    unittest.main()
