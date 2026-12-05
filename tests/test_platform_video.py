"""Video provider routing and metadata normalization, without network."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_video as video


def get_json(data):
    return Mock(return_value=(200, json.dumps(data), {}))


class VideoPlatformTests(unittest.TestCase):
    def test_ten_distinct_providers_have_real_individual_targets(self):
        self.assertEqual(len(video.PLATFORMS), 10)
        self.assertNotIn('youtube', video.PLATFORMS)
        for slug, spec in video.PLATFORMS.items():
            with self.subTest(platform=slug):
                self.assertEqual(spec['family'], 'video')
                self.assertEqual(video.detect(spec['example_url']), slug)
                self.assertTrue(video._target(slug, spec['example_url'])[1])

    def test_oembed_providers_retain_metadata_without_html_or_transcript(self):
        for platform in video.OEMBED:
            with self.subTest(platform=platform):
                get = get_json({'type': 'video', 'title': 'A video', 'author_name': 'Creator',
                                'description': '<p>Description</p><script>hidden</script>',
                                'html': '<iframe src="https://tracker.example"/>', 'duration': 0})
                data = video.fetch(platform, video.PLATFORMS[platform]['example_url'], 3, get)
                self.assertEqual(data['extraction_status'], 'metadata_only')
                self.assertEqual(data['transcript'], '')
                self.assertEqual(data['items'][0]['author'], 'Creator')
                self.assertEqual(data['items'][0]['duration'], 0)
                self.assertEqual(data['items'][0]['text'], 'Description')
                self.assertNotIn('iframe', json.dumps(data))
                self.assertNotIn('hidden', data['content'])
                self.assertEqual(get.call_count, 1)
                self.assertIn('format=json', get.call_args.args[0])

    def test_oembed_rejects_empty_titles_nonvideo_and_error_responses(self):
        for payload in ({'type': 'video'}, {'type': 'link', 'title': 'Website'},
                        {'error': 'not found'}, [], {'type': 'video', 'title': []}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                video.fetch('vimeo', 'https://vimeo.com/76979871', 3, get_json(payload))

    def test_host_spoofing_credentials_and_invalid_schemes_rejected_before_io(self):
        for target in ('file:///etc/hosts', 'https://vimeo.com.evil.example/1',
                       'https://example.org/vimeo.com/1', 'https://user:password@vimeo.com/1',
                       'https://vimeo.com', 'https://vimeo.com/not-a-number'):
            get = Mock()
            with self.subTest(url=target), self.assertRaises(ValueError):
                video.fetch('vimeo', target, 3, get)
            get.assert_not_called()

    def test_request_query_tracking_and_fragments_are_removed(self):
        get = get_json({'type': 'video', 'title': 'Video'})
        data = video.fetch('vimeo', 'https://vimeo.com/123?utm_source=tracking#private', 3, get)
        self.assertNotIn('tracking', get.call_args.args[0])
        self.assertNotIn('private', get.call_args.args[0])
        self.assertEqual(data['url'], 'https://vimeo.com/123')

    def test_dailymotion_uses_read_api_and_preserves_zero_counts(self):
        get = get_json({'id': 'x84qh53', 'title': 'Demo', 'owner.screenname': 'Creator',
                        'description': 'Description', 'created_time': 0, 'duration': 0, 'views_total': 0})
        data = video.fetch('dailymotion', 'https://dai.ly/x84qh53', 3, get)
        item = data['items'][0]
        self.assertEqual(item['views'], 0)
        self.assertEqual(item['created_at'], 0)
        self.assertEqual(item['url'], 'https://www.dailymotion.com/video/x84qh53')
        self.assertTrue(data['source_url'].startswith('https://api.dailymotion.com/video/x84qh53?'))
        with self.assertRaises(ValueError):
            video.fetch('dailymotion', 'https://dai.ly/x84qh53', 3, get_json({'id': 'other', 'title': 'Wrong'}))

    def test_peertube_custom_instance_and_short_id(self):
        get = get_json({'uuid': 'a-b', 'shortUUID': 'shortid', 'id': 42, 'name': 'Video',
                        'url': 'https://origin.example/videos/watch/a-b', 'description': 'Description',
                        'publishedAt': '2026-12-05T00:00:00Z', 'account': {'name': 'creator'}, 'views': 0})
        data = video.fetch('peertube', 'https://instance.example/w/shortid', 3, get)
        self.assertEqual(data['source_url'], 'https://instance.example/api/v1/videos/shortid')
        self.assertEqual(data['items'][0]['id'], 'a-b')
        self.assertEqual(data['items'][0]['author'], 'creator')
        self.assertEqual(data['items'][0]['created_at'], '2026-12-05T00:00:00Z')
        self.assertEqual(data['items'][0]['views'], 0)

    def test_peertube_wrong_resource_is_not_accepted(self):
        with self.assertRaises(ValueError):
            video.fetch('peertube', 'https://instance.example/w/shortid', 3,
                        get_json({'uuid': 'different', 'name': 'Wrong'}))

    def test_bilibili_application_error_is_not_a_successful_http_200(self):
        with self.assertRaisesRegex(ValueError, '-404'):
            video.fetch('bilibili', 'https://www.bilibili.com/video/BV1gk4y1w7vn', 3,
                        get_json({'code': -404, 'message': 'Not found'}))

    def test_bilibili_bv_and_av_identifiers_preserve_source_fields(self):
        data = {'code': 0, 'data': {'bvid': 'BV1gk4y1w7vn', 'aid': 123, 'title': 'Video',
                                  'owner': {'name': 'Creator'}, 'stat': {'view': 0}, 'pubdate': 0}}
        for target in ('BV1gk4y1w7vn', 'av123'):
            get = get_json(data)
            result = video.fetch('bilibili', 'https://www.bilibili.com/video/' + target, 3, get)
            self.assertEqual(result['items'][0]['metrics']['view'], 0)
            self.assertEqual(result['items'][0]['created_at'], 0)
            self.assertEqual(result['items'][0]['id'], 'BV1gk4y1w7vn')

    def test_internet_archive_requires_movie_metadata(self):
        payload = {'metadata': {'identifier': 'film', 'mediatype': 'movies', 'title': 'Film',
                                'description': ['First', 'Second'], 'creator': ['A', 'B'], 'date': '2008'}}
        data = video.fetch('internetarchive', 'https://archive.org/details/film', 3, get_json(payload))
        self.assertEqual(data['items'][0]['author'], 'A\nB')
        self.assertEqual(data['items'][0]['created_at'], '2008')
        self.assertIn('Second', data['items'][0]['text'])
        payload['metadata']['mediatype'] = 'texts'
        with self.assertRaises(ValueError):
            video.fetch('internetarchive', 'https://archive.org/details/film', 3, get_json(payload))

    def test_http_failure_and_rate_limits_propagate_without_fallback(self):
        get = Mock(side_effect=RuntimeError('HTTP 429'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            video.fetch('rumble', 'https://rumble.com/embed/v2g83rt/', 3, get)
        self.assertEqual(get.call_count, 1)
        get = Mock(return_value=(503, '{}', {}))
        with self.assertRaisesRegex(RuntimeError, '503'):
            video.fetch('rumble', 'https://rumble.com/embed/v2g83rt/', 3, get)

    def test_invalid_limit_fails_before_network(self):
        get = Mock()
        with self.assertRaises(ValueError):
            video.fetch('vimeo', 'https://vimeo.com/123', 0, get)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
