"""Messaging API schema and credential-boundary regressions; no network."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_messaging as messaging


class MessagingTests(unittest.TestCase):
    def test_exactly_ten_distinct_services(self):
        self.assertEqual(len(messaging.PLATFORMS), 10)
        self.assertEqual(len({p['name'] for p in messaging.PLATFORMS.values()}), 10)
        self.assertEqual({p['family'] for p in messaging.PLATFORMS.values()}, {'messaging'})

    def test_auto_detection_is_hostname_scoped(self):
        self.assertEqual(messaging.detect('https://app.slack.com/client/T/C1'), 'slack')
        self.assertEqual(messaging.detect('https://chat.zulip.org/'), 'zulip')
        self.assertIsNone(messaging.detect('https://slack.com.example.org/'))
        self.assertIsNone(messaging.detect('https://example.org/?q=https://slack.com'))

    def test_missing_credentials_never_issue_private_history_request(self):
        targets = {key: value['example_url'] for key, value in messaging.PLATFORMS.items()}
        targets.update(discord='https://discord.com/channels/1/2',
                       matrix='https://matrix.org/_matrix/client/v3/rooms/!room:matrix.org/messages',
                       zulip='https://chat.zulip.org/api/v1/messages?channel=public')
        for platform, target in targets.items():
            with self.subTest(platform=platform), patch.dict(os.environ, {}, clear=True):
                get = Mock()
                with self.assertRaisesRegex(RuntimeError, '^credentials_required:'):
                    messaging.fetch(platform, target, 3, get)
                get.assert_not_called()

    def test_public_discord_widget_does_not_export_members_or_invites(self):
        payload = {'id': '123', 'name': 'Community', 'instant_invite': 'private-ish-invite',
                   'members': [{'username': 'someone'}], 'channels': [{'id': '2', 'name': 'Room'}]}
        get = Mock(return_value=(200, json.dumps(payload), {}))
        result = messaging.fetch('discord', 'https://discord.com/api/v10/guilds/123/widget.json', 3, get)
        self.assertEqual(result['extraction_status'], 'metadata_only')
        self.assertEqual(result['items'][0]['title'], 'Room')
        self.assertNotIn('private-ish-invite', json.dumps(result))
        self.assertNotIn('someone', json.dumps(result))
        self.assertNotIn('Authorization', get.call_args.kwargs['headers'])

    def test_matrix_public_rooms_are_metadata_not_messages(self):
        payload = {'chunk': [{'room_id': '!abc:matrix.org', 'name': 'Room', 'topic': 'Topic', 'num_joined_members': 0}]}
        result = messaging.fetch('matrix', 'https://matrix.org/_matrix/client/v3/publicRooms', 3,
                                 Mock(return_value=(200, json.dumps(payload), {})))
        self.assertEqual(result['extraction_status'], 'metadata_only')
        self.assertEqual(result['items'][0]['member_count'], 0)
        self.assertEqual(result['type'], 'room_directory')

    def test_discord_message_permalink_fetches_only_the_requested_message(self):
        expected = 'https://discord.com/api/v10/channels/2/messages/3'
        message = {'id': '3', 'channel_id': '2', 'content': 'Requested message',
                   'author': {'id': 'author'}, 'timestamp': '2026-12-05T00:00:00Z'}
        newer = {'id': '4', 'channel_id': '2', 'content': 'Newer unrelated message'}

        def respond(url, **kwargs):
            return 200, json.dumps(message if url == expected else [newer]), {}

        for target in ('https://discord.com/channels/1/2/3', expected):
            with self.subTest(target=target), patch.dict(os.environ, {'SOCINT_DISCORD_TOKEN': 'test-token'}):
                get = Mock(side_effect=respond)
                result = messaging.fetch('discord', target, 25, get)
                self.assertEqual(get.call_args.args[0], expected)
                self.assertEqual(get.call_count, 1)
                self.assertEqual(result['source_url'], expected)
                self.assertEqual(result['type'], 'message')
                self.assertEqual([item['id'] for item in result['items']], ['3'])
                self.assertEqual(result['items'][0]['url'], expected)
                self.assertNotIn('unrelated', result['text'])

    def test_discord_specific_message_rejects_mismatched_response(self):
        for response in ({'id': '4', 'channel_id': '2', 'content': 'Wrong message'},
                         {'id': '3', 'channel_id': '9', 'content': 'Wrong channel'},
                         [{'id': '3', 'channel_id': '2', 'content': 'History instead of message'}]):
            get = Mock(return_value=(200, json.dumps(response), {}))
            with self.subTest(response=response), patch.dict(os.environ, {'SOCINT_DISCORD_TOKEN': 'test-token'}):
                with self.assertRaisesRegex(ValueError, 'requested message'):
                    messaging.fetch('discord', 'https://discord.com/channels/1/2/3', 3, get)
                self.assertEqual(get.call_count, 1)

    def test_discord_invalid_permalink_does_not_fall_back_to_environment_channel(self):
        env = {'SOCINT_DISCORD_TOKEN': 'test-token', 'SOCINT_DISCORD_CHANNEL_ID': '2'}
        get = Mock()
        with patch.dict(os.environ, env), self.assertRaisesRegex(ValueError, 'Discord URL'):
            messaging.fetch('discord', 'https://discord.com/channels/1/2/not-a-message-id', 3, get)
        get.assert_not_called()

    def test_zulip_web_public_default_is_not_personal_history(self):
        payload = {'result': 'success', 'messages': [{'id': 42, 'content': '<p>Message</p>',
                    'content_type': 'text/html', 'sender_full_name': 'Author', 'timestamp': 0, 'subject': 'Topic'}]}
        get = Mock(return_value=(200, json.dumps(payload), {}))
        with patch.dict(os.environ, {'SOCINT_ZULIP_API_KEY': 'do-not-send', 'SOCINT_ZULIP_EMAIL': 'private@example.org'}):
            result = messaging.fetch('zulip', 'https://chat.zulip.org/', 3, get)
        query = parse_qs(urlsplit(get.call_args.args[0]).query)
        self.assertEqual(json.loads(query['narrow'][0]), [{'operator': 'channels', 'operand': 'web-public'}])
        self.assertNotIn('Authorization', get.call_args.kwargs['headers'])
        self.assertEqual(result['items'][0]['text'], 'Message')
        self.assertEqual(result['items'][0]['created_at'], '1970-01-01T00:00:00+00:00')

    def test_slack_permalink_and_exported_item_url_select_exact_message(self):
        stamp = '1796437895.123456'
        message = {'ts': stamp, 'text': 'Requested message', 'user': 'author'}
        targets = ['https://workspace.slack.com/archives/C1/p1796437895123456',
                   'https://slack.com/api/conversations.history?channel=C1&latest=' + stamp + '&inclusive=true&limit=1']
        for target in targets:
            with self.subTest(target=target), patch.dict(os.environ, {'SOCINT_SLACK_TOKEN': 'test-token'}):
                get = Mock(return_value=(200, json.dumps({'ok': True, 'messages': [message]}), {}))
                result = messaging.fetch('slack', target, 25, get)
                params = parse_qs(urlsplit(get.call_args.args[0]).query)
                self.assertEqual(params, {'channel': ['C1'], 'oldest': [stamp], 'latest': [stamp],
                                          'inclusive': ['true'], 'limit': ['1']})
                self.assertEqual(result['type'], 'message')
                self.assertEqual([item['id'] for item in result['items']], [stamp])
                self.assertEqual(get.call_count, 1)
                round_trip = messaging.fetch('slack', result['items'][0]['url'], 25, get)
                self.assertEqual(round_trip['items'], result['items'])

    def test_slack_exact_message_rejects_missing_mismatched_or_extra_rows(self):
        message = {'ts': '1796437895.123456', 'text': 'Requested message'}
        other = {'ts': '1796437895.123457', 'text': 'Unrelated message'}
        for rows in ([], [other], [message, other]):
            with self.subTest(rows=rows), patch.dict(os.environ, {'SOCINT_SLACK_TOKEN': 'test-token'}):
                get = Mock(return_value=(200, json.dumps({'ok': True, 'messages': rows}), {}))
                with self.assertRaisesRegex(ValueError, 'requested message'):
                    messaging.fetch('slack', 'https://workspace.slack.com/archives/C1/p1796437895123456', 3, get)
                self.assertEqual(get.call_count, 1)

    def test_slack_invalid_targets_do_not_fall_back_to_environment_channel(self):
        targets = ['https://workspace.slack.com/archives/C1/not-a-message',
                   'https://workspace.slack.com/archives/C1/p1796437895123456/extra',
                   'https://workspace.slack.com/archives/C1?channel=C2',
                   'https://workspace.slack.com/archives/C1/p1796437895123456?thread_ts=1796437890.000000',
                   'https://slack.com/api/conversations.history?channel=C1&channel=C2',
                   'https://slack.com/api/conversations.history?channel=',
                   'https://slack.com/api/conversations.history?channel=C1&latest=1796437895.123456',
                   'https://slack.com/api/conversations.history?channel=C1&latest=invalid&inclusive=true&limit=1',
                   'https://slack.com/api/conversations.history?channel=C1&latest=1796437895.123456&oldest=1796437890.000000&inclusive=true&limit=1']
        for target in targets:
            with self.subTest(target=target), patch.dict(os.environ, {'SOCINT_SLACK_TOKEN': 'test-token', 'SOCINT_SLACK_CHANNEL_ID': 'C9'}):
                get = Mock()
                with self.assertRaises(ValueError):
                    messaging.fetch('slack', target, 3, get)
                get.assert_not_called()

    def test_all_ten_authorized_history_shapes(self):
        cases = {
            'discord': ('https://discord.com/channels/1/2', {'SOCINT_DISCORD_TOKEN': 'test-token'},
                        [{'id': '3', 'content': 'Message', 'author': {'id': 'author'}, 'timestamp': '2026-12-05T00:00:00Z'}]),
            'slack': ('https://app.slack.com/client/T1/C1', {'SOCINT_SLACK_TOKEN': 'test-token'},
                      {'ok': True, 'messages': [{'ts': '100.000001', 'text': 'Message', 'user': 'author'}]}),
            'matrix': ('https://example.org/_matrix/client/v3/rooms/!room:example.org/messages',
                       {'SOCINT_MATRIX_TOKEN': 'test-token', 'SOCINT_MATRIX_BASE_URL': 'https://example.org'},
                       {'chunk': [{'type': 'm.room.message', 'event_id': '$event', 'content': {'body': 'Message'}, 'sender': 'author', 'origin_server_ts': 100000}]}),
            'zulip': ('https://example.org/api/v1/messages?channel=general',
                      {'SOCINT_ZULIP_EMAIL': 'bot@example.org', 'SOCINT_ZULIP_API_KEY': 'test-token', 'SOCINT_ZULIP_BASE_URL': 'https://example.org'},
                      {'result': 'success', 'messages': [{'id': 3, 'content': 'Message', 'content_type': 'text/x-markdown', 'sender_full_name': 'author', 'timestamp': 100}]}),
            'rocketchat': ('https://example.org/channel/general',
                          {'SOCINT_ROCKETCHAT_TOKEN': 'test-token', 'SOCINT_ROCKETCHAT_USER_ID': 'author', 'SOCINT_ROCKETCHAT_BASE_URL': 'https://example.org'},
                          {'success': True, 'messages': [{'_id': '3', 'msg': 'Message', 'u': {'username': 'author'}, 'ts': '2026-12-05T00:00:00Z'}]}),
            'mattermost': ('https://example.org/api/v4/channels/abc/posts',
                          {'SOCINT_MATTERMOST_TOKEN': 'test-token', 'SOCINT_MATTERMOST_BASE_URL': 'https://example.org'},
                          {'order': ['3'], 'posts': {'3': {'id': '3', 'message': 'Message', 'user_id': 'author', 'create_at': 100000}}}),
            'msteams': ('https://graph.microsoft.com/v1.0/teams/team/channels/channel/messages',
                        {'SOCINT_TEAMS_TOKEN': 'test-token'},
                        {'value': [{'id': '3', 'body': {'content': '<p>Message</p>', 'contentType': 'html'}, 'from': {'user': {'displayName': 'author'}}, 'createdDateTime': '2026-12-05T00:00:00Z'}]}),
            'googlechat': ('https://chat.googleapis.com/v1/spaces/space/messages',
                           {'SOCINT_GOOGLECHAT_TOKEN': 'test-token'},
                           {'messages': [{'name': 'spaces/space/messages/3', 'text': 'Message', 'sender': {'displayName': 'author'}, 'createTime': '2026-12-05T00:00:00Z'}]}),
            'webex': ('https://webexapis.com/v1/messages?roomId=room', {'SOCINT_WEBEX_TOKEN': 'test-token'},
                      {'items': [{'id': '3', 'text': 'Message', 'personId': 'author', 'created': '2026-12-05T00:00:00Z'}]}),
            'twist': ('https://api.twist.com/api/v3/comments/get?thread_id=1', {'SOCINT_TWIST_TOKEN': 'test-token'},
                      [{'id': 3, 'content': 'Message', 'creator': 'author', 'posted_ts': 100}]),
        }
        for platform, (url, env, payload) in cases.items():
            with self.subTest(platform=platform), patch.dict(os.environ, env, clear=True):
                get = Mock(return_value=(200, json.dumps(payload), {}))
                result = messaging.fetch(platform, url, 1, get)
                self.assertEqual(result['extraction_status'], 'authenticated_api')
                self.assertEqual(result['items'][0]['text'], 'Message')
                self.assertEqual(result['items'][0]['author'], 'author')
                self.assertTrue(result['items'][0]['created_at'])
                self.assertEqual(len(result['items']), 1)
                self.assertNotIn('test-token', json.dumps(result))
                self.assertNotIn('test-token', get.call_args.args[0])
                self.assertEqual(get.call_count, 1)

    def test_self_hosted_credentials_cannot_be_forwarded_to_another_origin(self):
        env = {'SOCINT_MATTERMOST_TOKEN': 'test-token', 'SOCINT_MATTERMOST_BASE_URL': 'https://trusted.example'}
        get = Mock()
        with patch.dict(os.environ, env), self.assertRaisesRegex(ValueError, 'origin'):
            messaging.fetch('mattermost', 'https://evil.example/api/v4/channels/a/posts', 3, get)
        get.assert_not_called()

    def test_url_credentials_and_non_https_are_rejected(self):
        get = Mock()
        for url in ('https://user:pass@slack.com/api/conversations.history',
                    'https://slack.com/api/conversations.history?token=secret',
                    'http://slack.com/api/conversations.history'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                messaging.fetch('slack', url, 3, get)
        get.assert_not_called()

    def test_invalid_secret_cannot_appear_in_request_error(self):
        get = Mock()
        with patch.dict(os.environ, {'SOCINT_SLACK_TOKEN': 'secret\nheader'}), self.assertRaises(ValueError) as caught:
            messaging.fetch('slack', 'https://slack.com/api/conversations.history?channel=C1', 3, get)
        self.assertNotIn('secret', str(caught.exception))
        get.assert_not_called()

    def test_api_error_empty_and_malformed_are_not_success(self):
        for payload in ({'ok': False, 'error': 'not_authed'}, {'ok': True, 'messages': []}, {'ok': True, 'messages': 'broken'}):
            with patch.dict(os.environ, {'SOCINT_SLACK_TOKEN': 'test-token'}), self.assertRaises((RuntimeError, ValueError)):
                messaging.fetch('slack', 'https://slack.com/api/conversations.history?channel=C1', 3,
                                Mock(return_value=(200, json.dumps(payload), {})))

    def test_no_attempt_to_decrypt_matrix_events(self):
        payload = {'chunk': [{'event_id': '$a', 'type': 'm.room.encrypted', 'content': {'ciphertext': 'secret'}}]}
        env = {'SOCINT_MATRIX_TOKEN': 'test-token', 'SOCINT_MATRIX_BASE_URL': 'https://example.org'}
        with patch.dict(os.environ, env), self.assertRaises(ValueError):
            messaging.fetch('matrix', 'https://example.org/_matrix/client/v3/rooms/!room/messages', 3,
                            Mock(return_value=(200, json.dumps(payload), {})))

    def test_rate_limit_has_no_fallback_or_retry(self):
        get = Mock(side_effect=RuntimeError('HTTP 429; Retry-After: 60'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            messaging.fetch('matrix', 'https://matrix.org/_matrix/client/v3/publicRooms', 3, get)
        self.assertEqual(get.call_count, 1)


if __name__ == '__main__':
    unittest.main()
