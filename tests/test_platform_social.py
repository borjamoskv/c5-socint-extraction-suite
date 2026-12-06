"""Offline contracts derived from official API docs and observed responses."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_social as social


def response(payload):
    return Mock(return_value=(200, json.dumps(payload), {}))


def status(identifier='123', visibility='public'):
    return {'id': identifier, 'url': 'https://server.example/notice/' + identifier,
            'content': '<p>Actual &amp; text</p>', 'created_at': '2026-12-05T00:00:00Z',
            'account': {'acct': 'author'}, 'visibility': visibility, 'media_attachments': []}


class SocialPlatformTests(unittest.TestCase):
    def test_exactly_ten_distinct_registered_platforms(self):
        self.assertEqual(len(social.PLATFORMS), 10)
        self.assertEqual({v['family'] for v in social.PLATFORMS.values()}, {'social'})
        self.assertNotIn('mastodon', social.PLATFORMS)
        for name, spec in social.PLATFORMS.items():
            self.assertEqual(social.detect(spec['example_url']), name)
            self.assertTrue(spec['docs_url'].startswith('https://'))

    def test_host_spoofing_and_credentials_rejected(self):
        self.assertIsNone(social.detect('https://www.flickr.com.evil.example/feed'))
        self.assertIsNone(social.detect('https://example.org/?next=https://flickr.com'))
        get = Mock()
        for target in ('file:///etc/hosts', 'https://user:pass@www.flickr.com', 'https://example.org'):
            with self.assertRaises(ValueError):
                social.fetch('flickr', target, 3, get)
        get.assert_not_called()

    def test_invalid_limit_rejected_before_network(self):
        get = Mock()
        for limit in (0, -1, 1.5):
            with self.assertRaises(ValueError):
                social.fetch('flickr', 'https://flickr.com', limit, get)
        get.assert_not_called()

    def test_flickr_preserves_authors_dates_and_query(self):
        get = response({'items': [{'title': 'Photo', 'link': 'https://flickr.com/photos/1@N01/2',
                                  'description': '<p>Actual description</p>', 'author': 'Photographer',
                                  'published': '2026-12-05T00:00:00Z', 'date_taken': '2026-12-04T00:00:00Z'}]})
        data = social.fetch('flickr', 'https://www.flickr.com/services/feeds/photos_public.gne?tags=nature', 3, get)
        self.assertIn('tags=nature', get.call_args.args[0])
        self.assertEqual(data['items'][0]['author'], 'Photographer')
        self.assertEqual(data['items'][0]['text'], 'Actual description')
        self.assertEqual(data['items'][0]['created_at'], '2026-12-05T00:00:00Z')

    def test_flickr_rejects_unresolved_vanity_name(self):
        with self.assertRaises(ValueError):
            social.fetch('flickr', 'https://flickr.com/photos/vanity', 3, Mock())

    def test_flickr_does_not_replace_photo_or_different_user_with_feed(self):
        for target in ('https://flickr.com/photos/123@N01/999',
                       'https://flickr.com/photos/123@N01? id=456@N02'.replace('? ', '?'),
                       'https://flickr.com/services/feeds/photos_public.gne?ids=123@N01,456@N02'):
            get = Mock()
            with self.assertRaises(ValueError):
                social.fetch('flickr', target, 3, get)
            get.assert_not_called()

    def test_flickr_empty_or_wrong_shape_is_failure(self):
        for payload in ({'items': []}, {'message': 'Login required'}):
            with self.assertRaises(ValueError):
                social.fetch('flickr', 'https://flickr.com', 3, response(payload))

    def test_deviantart_uses_artwork_link_not_signed_cdn_link(self):
        target = social.PLATFORMS['deviantart']['example_url']
        get = response({'title': 'Artwork', 'author_name': 'Artist', 'pubdate': '2026-12-05',
                        'type': 'photo', 'url': 'https://cdn.example/image?token=capability'})
        data = social.fetch('deviantart', target, 3, get)
        self.assertEqual(data['items'][0]['url'], target)
        self.assertEqual(data['extraction_status'], 'metadata_only')
        self.assertEqual(data['text'], '')
        self.assertNotIn('capability', json.dumps(data))

    def test_deviantart_missing_metadata_is_failure(self):
        with self.assertRaises(ValueError):
            social.fetch('deviantart', social.PLATFORMS['deviantart']['example_url'], 3, response({'html': '<iframe/>'}))

    def test_akkoma_and_friendica_read_public_local_timeline(self):
        for platform in ('akkoma', 'friendica'):
            get = response([status(), status('124')])
            data = social.fetch(platform, 'https://server.example', 1, get)
            self.assertIn('/api/v1/timelines/public?limit=1&local=true', get.call_args.args[0])
            self.assertEqual(len(data['items']), 1)
            self.assertEqual(data['items'][0]['text'], 'Actual & text')
            self.assertEqual(data['items'][0]['author'], 'author')

    def test_private_statuses_are_not_collected(self):
        get = response([status(visibility='private')])
        with self.assertRaises(ValueError):
            social.fetch('akkoma', 'https://server.example', 3, get)

    def test_misskey_read_only_post_preserves_note_content(self):
        get = response([{'id': 'note1', 'createdAt': '2026-12-05', 'text': 'Actual note',
                         'visibility': 'public', 'user': {'username': 'author'}, 'files': []}])
        data = social.fetch('misskey', 'https://server.example', 3, get)
        self.assertEqual(get.call_args.kwargs['method'], 'POST')
        self.assertEqual(json.loads(get.call_args.kwargs['data']), {'limit': 3})
        self.assertEqual(data['items'][0]['url'], 'https://server.example/notes/note1')
        self.assertEqual(data['items'][0]['created_at'], '2026-12-05')

    def test_misskey_note_show_matches_requested_id(self):
        get = response({'id': 'note1', 'createdAt': '2026-12-05', 'text': 'Actual note',
                        'visibility': 'public', 'user': {'username': 'author'}})
        data = social.fetch('misskey', 'https://server.example/notes/note1', 3, get)
        self.assertEqual(json.loads(get.call_args.kwargs['data']), {'noteId': 'note1'})
        self.assertEqual(data['items'][0]['id'], 'note1')

    def test_misskey_api_errors_do_not_become_empty_success(self):
        with self.assertRaises(RuntimeError):
            social.fetch('misskey', 'https://server.example', 3, response({'error': {'code': 'LTL_DISABLED'}}))

    def test_misskey_renote_keeps_source_author_and_media_separate(self):
        note = {'id': 'share1', 'text': None, 'visibility': 'public', 'user': {'username': 'sharer'},
                'createdAt': '2026-12-05', 'renoteId': 'original1', 'files': [],
                'renote': {'id': 'original1', 'text': 'Original caption', 'visibility': 'public',
                           'createdAt': '2026-12-04', 'user': {'username': 'artist', 'host': 'other.example'},
                           'files': [{'id': 'file1', 'type': 'image/webp', 'name': 'photo.webp',
                                      'comment': 'Original description', 'url': 'https://cdn.example/photo.webp'}]}}
        data = social.fetch('misskey', 'https://server.example', 3, response([note]))
        item = data['items'][0]
        self.assertEqual(item['text'], '')
        self.assertEqual(item['author'], 'sharer')
        self.assertEqual(item['renote']['text'], 'Original caption')
        self.assertEqual(item['renote']['author'], 'artist@other.example')
        self.assertEqual(item['renote']['created_at'], '2026-12-04')
        self.assertEqual(item['renote']['attachments'][0]['url'], 'https://cdn.example/photo.webp')

    def test_misskey_media_only_retains_links_without_inventing_text(self):
        note = {'id': 'media1', 'text': None, 'visibility': 'public',
                'files': [{'id': 'file1', 'type': 'image/png', 'url': 'https://cdn.example/image.png'}]}
        item = social.fetch('misskey', 'https://server.example', 3, response([note]))['items'][0]
        self.assertEqual(item['text'], '')
        self.assertIsNone(item['title'])
        self.assertEqual(item['media_count'], 1)
        self.assertEqual(item['attachments'][0]['mime_type'], 'image/png')

    def test_misskey_unresolved_private_or_empty_renote_is_not_content(self):
        for renote in (None, {'id': 'private1', 'text': 'Private', 'visibility': 'followers'},
                       {'id': 'empty1', 'text': None, 'visibility': 'public'}):
            note = {'id': 'share1', 'text': None, 'visibility': 'public', 'renoteId': 'original1',
                    'renote': renote, 'files': []}
            with self.assertRaises(ValueError):
                social.fetch('misskey', 'https://server.example', 3, response([note]))

    def test_returned_ids_must_match_requested_status_or_note(self):
        with self.assertRaises(ValueError):
            social.fetch('akkoma', 'https://server.example/notice/123', 3, response(status('456')))
        with self.assertRaises(ValueError):
            social.fetch('misskey', 'https://server.example/notes/note1', 3,
                         response({'id': 'note2', 'text': 'Wrong note', 'visibility': 'public'}))

    def test_required_tokens_fail_before_network(self):
        env = {name: '' for name in ('SOCINT_PIXELFED_ACCESS_TOKEN', 'SOCINT_TIKTOK_ACCESS_TOKEN',
                                     'SOCINT_LINKEDIN_ACCESS_TOKEN', 'SOCINT_PINTEREST_ACCESS_TOKEN',
                                     'SOCINT_THREADS_ACCESS_TOKEN')}
        with patch.dict(social.os.environ, env):
            for name in ('pixelfed', 'tiktok', 'linkedin', 'pinterest', 'threads'):
                get = Mock()
                with self.assertRaisesRegex(RuntimeError, 'credentials_required:'):
                    social.fetch(name, social.PLATFORMS[name]['example_url'], 3, get)
                get.assert_not_called()

    def test_invalid_token_never_reaches_transport_or_error_text(self):
        for token in ('audit-secret\nmalformed', 'audit-secret\r', 'audit-secret\x00',
                      'audit-secret secret', 'audit-secret\u2603'):
            get = Mock()
            with patch.object(social.os, 'environ', {'SOCINT_PINTEREST_ACCESS_TOKEN': token}):
                with self.assertRaises(ValueError) as caught:
                    social.fetch('pinterest', 'https://www.pinterest.com/me', 3, get)
            self.assertNotIn('audit-secret', str(caught.exception))
            get.assert_not_called()

    def test_pixelfed_token_is_bound_to_https_origin(self):
        env = {'SOCINT_PIXELFED_ACCESS_TOKEN': 'synthetic', 'SOCINT_PIXELFED_ORIGIN': 'https://trusted.example'}
        with patch.dict(social.os.environ, env):
            for url in ('https://untrusted.example', 'http://trusted.example'):
                get = Mock()
                with self.assertRaises(ValueError):
                    social.fetch('pixelfed', url, 3, get)
                get.assert_not_called()
            get = response([status()])
            social.fetch('pixelfed', 'https://trusted.example', 3, get)
            self.assertEqual(get.call_args.kwargs['headers']['Authorization'], 'Bearer synthetic')

    def test_tiktok_authorized_query_matches_source_id(self):
        target = social.PLATFORMS['tiktok']['example_url']
        get = response({'data': {'videos': [{'id': '6718335390845095173', 'title': 'Real title',
                                           'video_description': 'Real caption', 'create_time': 100}]},
                        'error': {'code': 'ok'}})
        with patch.dict(social.os.environ, {'SOCINT_TIKTOK_ACCESS_TOKEN': 'synthetic'}):
            data = social.fetch('tiktok', target, 3, get)
        self.assertEqual(data['text'], 'Real caption')
        self.assertEqual(data['items'][0]['title'], 'Real title')
        self.assertEqual(get.call_args.kwargs['method'], 'POST')
        self.assertEqual(json.loads(get.call_args.kwargs['data'])['filters']['video_ids'], ['6718335390845095173'])
        self.assertNotIn('synthetic', json.dumps(data))

    def test_tiktok_player_configuration_is_not_metadata(self):
        with patch.dict(social.os.environ, {'SOCINT_TIKTOK_ACCESS_TOKEN': 'synthetic'}):
            with self.assertRaises(ValueError):
                social.fetch('tiktok', social.PLATFORMS['tiktok']['example_url'], 3,
                             response({'embed_product_id': '6718335390845095173', 'html': '<iframe/>'}))

    def test_linkedin_own_profile_excludes_email(self):
        get = response({'sub': 'id1', 'name': 'Member', 'email': 'private@example.org'})
        with patch.dict(social.os.environ, {'SOCINT_LINKEDIN_ACCESS_TOKEN': 'synthetic'}):
            data = social.fetch('linkedin', 'https://www.linkedin.com/me', 3, get)
        self.assertEqual(data['items'][0]['id'], 'id1')
        self.assertNotIn('private@example.org', json.dumps(data))
        self.assertEqual(data['extraction_status'], 'metadata_only')

    def test_authenticated_adapter_does_not_replace_arbitrary_profile(self):
        for platform, target in [('linkedin', 'https://www.linkedin.com/in/somebody'),
                                 ('threads', 'https://threads.com/@somebody')]:
            get = Mock()
            with self.assertRaises(ValueError):
                social.fetch(platform, target, 3, get)
            get.assert_not_called()

    def test_pinterest_and_threads_normalize_auth_results(self):
        cases = [('pinterest', {'items': [{'id': '1', 'title': 'Pin', 'description': 'Body',
                                          'board_owner': {'username': 'Owner'}}]}),
                 ('threads', {'data': [{'id': '1', 'text': 'Body', 'username': 'Owner',
                                       'permalink': 'https://www.threads.com/@owner/post/a', 'timestamp': '2026-12-05'}]})]
        for platform, payload in cases:
            get = response(payload)
            with patch.dict(social.os.environ, {'SOCINT_' + platform.upper() + '_ACCESS_TOKEN': 'synthetic'}):
                data = social.fetch(platform, social.PLATFORMS[platform]['example_url'], 3, get)
            self.assertEqual(data['items'][0]['text'], 'Body')
            self.assertEqual(data['items'][0]['author'], 'Owner')
            self.assertNotIn('synthetic', get.call_args.args[0])

    def test_pinterest_direct_pin_must_match_requested_id(self):
        get = response({'id': '456', 'title': 'Different pin'})
        with patch.dict(social.os.environ, {'SOCINT_PINTEREST_ACCESS_TOKEN': 'synthetic'}):
            with self.assertRaisesRegex(ValueError, 'does not match'):
                social.fetch('pinterest', 'https://www.pinterest.com/pin/123/', 3, get)

    def test_transport_failure_has_no_mirror_or_retry(self):
        get = Mock(side_effect=RuntimeError('HTTP 429'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            social.fetch('flickr', 'https://flickr.com', 3, get)
        self.assertEqual(get.call_count, 1)


if __name__ == '__main__':
    unittest.main()
