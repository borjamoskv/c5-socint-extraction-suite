"""Synthetic regressions derived from real public-service responses."""
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import core


class LiveAdapterTests(unittest.TestCase):
    def test_x_profile_uses_the_current_v2_endpoint(self):
        payload = {"code": 200, "user": {"screen_name": "NASA", "name": "NASA"}}
        with patch.object(core, "http_get", return_value=(200, json.dumps(payload), {})) as get:
            data = core.XAdapter.fetch_profile("NASA")
        self.assertEqual(get.call_args.args[0], "https://api.fxtwitter.com/2/profile/NASA")
        self.assertEqual(data["url"], "https://x.com/NASA")
        self.assertEqual(data["source_url"], get.call_args.args[0])

    def test_telegram_extra_attributes_nested_text_and_message_metadata(self):
        page = '''<div class="tgme_widget_message js-widget_message" data-post="example/7">
          <div class="tgme_widget_message_text js-message_text" dir="auto">Hello <b>world</b><br>Second line<div>Nested text</div></div>
          <span class="tgme_widget_message_views">1.2K</span><time datetime="2026-12-05T00:00:00+00:00"></time></div>
          <div class="tgme_widget_message js-widget_message" data-post="example/8">
          <div class="tgme_widget_message_text js-message_text" dir="auto">Another message</div></div>'''
        with patch.object(core, 'http_get', return_value=(200, page, {})):
            data = core.TelegramAdapter.fetch_channel('example', '7')
        self.assertEqual(data['total_messages'], 1)
        message = data['messages'][0]
        self.assertEqual(message['id'], '7')
        self.assertEqual(message['views'], '1.2K')
        self.assertEqual(message['created_at'], '2026-12-05T00:00:00+00:00')
        self.assertIn('Hello world', message['text'])
        self.assertIn('Nested text', message['text'])
        self.assertNotIn('Another', data['text'])

    def test_telegram_empty_preview_is_not_a_success(self):
        with patch.object(core, 'http_get', return_value=(200, '<html>Open Telegram</html>', {})):
            with self.assertRaises(RuntimeError):
                core.TelegramAdapter.fetch_channel('example')

    def test_youtube_metadata_is_never_claimed_to_be_a_transcript(self):
        payload = {'title': 'A real title', 'author_name': 'Example', 'thumbnail_url': 'https://example.org/image.jpg'}
        with patch.object(core, 'http_get', return_value=(200, json.dumps(payload), {})) as get:
            data = core.YouTubeAdapter.fetch_video('jNQXAC9IVRw')
        self.assertEqual(get.call_count, 1)
        self.assertEqual(data['transcript'], '')
        self.assertEqual(data['extraction_status'], 'metadata_only')
        self.assertIn('not_available', data['transcript_status'])
        self.assertEqual(data['title'], 'A real title')

    def test_youtube_failure_is_not_replaced_by_invented_metadata(self):
        with patch.object(core, 'http_get', side_effect=RuntimeError('unavailable')):
            with self.assertRaises(RuntimeError):
                core.YouTubeAdapter.fetch_video('jNQXAC9IVRw')

    def test_youtube_query_order_and_short_urls(self):
        for url in ('https://www.youtube.com/watch?feature=share&v=jNQXAC9IVRw',
                    'https://youtu.be/jNQXAC9IVRw?t=1',
                    'https://www.youtube.com/shorts/jNQXAC9IVRw'):
            self.assertEqual(core.YouTubeAdapter.parse_url(url)['video_id'], 'jNQXAC9IVRw')
        self.assertIsNone(core.YouTubeAdapter.parse_url('https://evil.example/youtube.com/watch?v=jNQXAC9IVRw'))

    def test_wikipedia_identifies_client_and_preserves_revision_ids(self):
        payload = {'query': {'pages': {'1': {'pageid': 1, 'title': 'Test', 'revisions': [
            {'revid': 10, 'parentid': 9, 'timestamp': '2026-12-05T00:00:00Z', 'comment': 'Edit'}]}}}}
        with patch.object(core, 'http_get', return_value=(200, json.dumps(payload), {})) as get:
            data = core.WikipediaAdapter.fetch_revisions('en', 'Test', limit=3)
        self.assertEqual(data['revisions'][0]['revid'], 10)
        self.assertIn('rvlimit=3', get.call_args.args[0])
        self.assertIn('maxlag=5', get.call_args.args[0])
        self.assertNotIn('Mozilla', core.USER_AGENT)

    def test_wikipedia_api_errors_and_missing_pages_do_not_become_consensus(self):
        for payload in ({'error': {'code': 'maxlag', 'info': 'busy'}},
                        {'query': {'pages': {'-1': {'missing': '', 'title': 'Missing'}}}}):
            with patch.object(core, 'http_get', return_value=(200, json.dumps(payload), {})):
                with self.assertRaises(RuntimeError):
                    core.WikipediaAdapter.fetch_revisions('en', 'Missing')

    def test_reddit_without_credentials_sends_no_request(self):
        with patch.dict(core.os.environ, {"REDDIT_ACCESS_TOKEN": "", "REDDIT_USER_AGENT": ""}), patch.object(core, "http_get") as get:
            with self.assertRaisesRegex(RuntimeError, "REDDIT_ACCESS_TOKEN"):
                core.RedditAdapter.fetch_subreddit("Python")
        get.assert_not_called()

    def test_reddit_uses_oauth_and_preserves_a_zero_ratio(self):
        payload = {"data": {"children": [{"kind": "t3", "data": {
            "id": "a", "title": "Post", "permalink": "/r/Python/comments/a/post/",
            "upvote_ratio": 0.0, "num_comments": 4}}]}}
        env = {"REDDIT_ACCESS_TOKEN": "test-token", "REDDIT_USER_AGENT": "test-client"}
        with patch.dict(core.os.environ, env), patch.object(core, "http_get", return_value=(200, json.dumps(payload), {})) as get:
            data = core.RedditAdapter.fetch_subreddit("Python", limit=3)
        self.assertEqual(get.call_args.args[0], "https://oauth.reddit.com/r/Python/hot?limit=3")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(data["posts"][0]["upvote_ratio"], 0.0)
        self.assertEqual(data["posts"][0]["controversy_index"], 2.0)
        self.assertEqual(data["source_format"], "oauth_json")

    def test_reddit_rate_limit_does_not_fall_back_to_rss_or_a_mirror(self):
        env = {"REDDIT_ACCESS_TOKEN": "test-token", "REDDIT_USER_AGENT": "test-client"}
        with patch.dict(core.os.environ, env), patch.object(core, "http_get", side_effect=core.RateLimitError("429")) as get:
            with self.assertRaises(core.RateLimitError):
                core.RedditAdapter.fetch_subreddit("Python")
        self.assertEqual(get.call_count, 1)

    def test_authentication_redirect_cannot_leak_token(self):
        request = core.urllib.request.Request("https://oauth.reddit.com/r/Python/hot", headers={"Authorization": "Bearer test-token"})
        handler = core._CredentialRedirectHandler()
        with self.assertRaises(RuntimeError):
            handler.redirect_request(request, None, 302, "Found", {}, "https://example.org/capture")

    def test_http_429_is_not_retried(self):
        error = urllib.error.HTTPError('https://example.org', 429, 'Too Many Requests', {'Retry-After': '60'}, io.BytesIO())
        with patch.object(core.urllib.request, 'urlopen', side_effect=error) as get, patch.object(core.time, 'sleep') as sleep:
            with self.assertRaises(RuntimeError) as caught:
                core.http_get('https://example.org')
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()
        self.assertIn('Retry-After: 60', str(caught.exception))

    def test_hn_limits_and_timestamps_are_retained(self):
        payload = {'id': 1, 'title': 'Post', 'children': [
            {'id': n, 'author': 'reader', 'text': 'Comment', 'created_at_i': 100+n,
             'created_at': '2026-12-05T00:00:00Z', 'children': []} for n in range(5)]}
        with patch.object(core, 'http_get', return_value=(200, json.dumps(payload), {})):
            data = core.HackerNewsAdapter.fetch_item('1', comment_limit=2, depth=1)
        self.assertEqual(len(data['comments']), 2)
        self.assertEqual(data['comments'][0]['created_utc'], 100)
        self.assertEqual(data['comments'][0]['id'], '0')


if __name__ == '__main__':
    unittest.main()
