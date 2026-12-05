"""Wiki service routing and revision evidence semantics without network."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_wikis as wikis


def response():
    return {'query': {'pages': [{'pageid': 42, 'title': 'Resolved page', 'revisions': [
        {'revid': 103, 'parentid': 102, 'timestamp': '2026-12-05T00:00:00Z',
         'user': 'Editor', 'comment': 'Updated source', 'size': 0},
        {'revid': 102, 'parentid': 101, 'timestamp': '2026-12-04T00:00:00Z',
         'comment': '', 'size': 500},
        {'revid': 101, 'parentid': 100, 'timestamp': '2026-12-03T00:00:00Z',
         'userhidden': True, 'commenthidden': True},
    ]}]}, 'continue': {'rvcontinue': '20261203000000|101', 'continue': '||'}}


def getter(data):
    return Mock(return_value=(200, json.dumps(data), {'Content-Type': 'application/json'}))


class WikiPlatformTests(unittest.TestCase):
    def test_ten_distinct_service_routes(self):
        self.assertEqual(len(wikis.PLATFORMS), 10)
        self.assertNotIn('wikipedia', wikis.PLATFORMS)
        for platform, definition in wikis.PLATFORMS.items():
            with self.subTest(platform=platform):
                self.assertEqual(wikis.detect(definition['example_url']), platform)
                get = getter(response())
                data = wikis.fetch(platform, definition['example_url'], 2, get)
                requested = urlsplit(get.call_args.args[0])
                self.assertEqual(requested.path, definition['api_path'])
                self.assertEqual(parse_qs(requested.query)['rvlimit'], ['2'])
                self.assertEqual(parse_qs(requested.query)['maxlag'], ['5'])
                self.assertEqual(data['platform'], platform)
                self.assertEqual(len(data['items']), 2)

    def test_revision_ids_dates_source_and_nulls_are_preserved(self):
        get = getter(response())
        original = 'https://starwars.fandom.com/wiki/Darth_Vader'
        data = wikis.fetch('fandom', original, 3, get)
        self.assertEqual(data['requested_url'], original)
        self.assertEqual(data['title'], 'Resolved page')
        self.assertEqual(data['items'][0]['id'], '103')
        self.assertEqual(data['items'][0]['size_bytes'], 0)
        self.assertEqual(data['items'][0]['created_at'], '2026-12-05T00:00:00Z')
        self.assertEqual(data['items'][0]['url'], 'https://starwars.fandom.com/wiki/Resolved_page?oldid=103')
        self.assertIsNone(data['items'][1]['author'])
        self.assertEqual(data['items'][1]['edit_summary'], '')
        self.assertEqual(data['content_scope'], 'revision_metadata')
        self.assertEqual(data['text'], 'Updated source')
        self.assertIn('rvcontinue', data['continuation'])
        get.assert_called_once()

    def test_hidden_editor_and_comment_stay_hidden(self):
        payload = response()
        hidden = payload['query']['pages'][0]['revisions'][2]
        hidden.update(user='Do not expose', comment='Do not expose')
        data = wikis.fetch('wikidata', wikis.PLATFORMS['wikidata']['example_url'], 3, getter(payload))
        self.assertIsNone(data['items'][2]['author'])
        self.assertIsNone(data['items'][2]['edit_summary'])
        self.assertTrue(data['items'][2]['author_hidden'])
        self.assertNotIn('Do not expose', json.dumps(data))

    def test_invalid_missing_empty_and_error_payloads_fail(self):
        malformed = copy.deepcopy(response())
        malformed['query']['pages'][0]['revisions'][0]['revid'] = True
        for payload in ([], {}, {'error': {'code': 'maxlag', 'info': 'busy'}},
                        {'query': {'pages': [{'title': 'Missing', 'missing': True}]}},
                        {'query': {'pages': [{'title': 'Empty', 'pageid': 1, 'revisions': []}]}},
                        malformed):
            with self.subTest(payload=payload):
                with self.assertRaises((ValueError, RuntimeError)):
                    wikis.fetch('archwiki', wikis.PLATFORMS['archwiki']['example_url'], 3, getter(payload))

    def test_http_failure_does_not_fall_back_to_another_service(self):
        get = Mock(side_effect=RuntimeError('HTTP 429; Retry-After: 60'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            wikis.fetch('wikigg', wikis.PLATFORMS['wikigg']['example_url'], 3, get)
        get.assert_called_once()

    def test_titles_are_decoded_once_and_encoded_for_the_api(self):
        get = getter(response())
        wikis.fetch('uesp', 'https://en.uesp.net/wiki/Skyrim%3ATest_%26_Example', 3, get)
        params = parse_qs(urlsplit(get.call_args.args[0]).query)
        self.assertEqual(params['titles'], ['Skyrim:Test & Example'])
        wikis.fetch('wikisource', 'https://en.wikisource.org/w/index.php?title=The_Time_Machine', 3, get)
        self.assertEqual(parse_qs(urlsplit(get.call_args.args[0]).query)['titles'], ['The Time Machine'])

    def test_lookalike_hosts_credentials_and_ambiguous_titles_send_no_request(self):
        urls = ['https://en.wiktionary.org.evil.example/wiki/test',
                'https://user:secret@en.wiktionary.org/wiki/test',
                'file:///wiki/test', 'https://en.wiktionary.org/wiki/A%7CB',
                'https://en.wiktionary.org/wiki/test?oldid=1',
                'https://en.wiktionary.org/wiki/test?oldid=',
                'https://en.wiktionary.org/w/index.php?title=a&title=b',
                'https://en.wiktionary.org/wiki/']
        for url in urls:
            with self.subTest(url=url):
                get = Mock()
                with self.assertRaises(ValueError):
                    wikis.fetch('wiktionary', url, 3, get)
                get.assert_not_called()
        self.assertIsNone(wikis.detect(urls[0]))
        self.assertIsNone(wikis.detect(urls[1]))

    def test_legacy_page_maps_and_duplicate_revisions(self):
        payload = response()
        page = payload['query']['pages'][0]
        page['revisions'].insert(1, copy.deepcopy(page['revisions'][0]))
        payload['query']['pages'] = {'42': page}
        data = wikis.fetch('miraheze', wikis.PLATFORMS['miraheze']['example_url'], 3, getter(payload))
        self.assertEqual([item['id'] for item in data['items']], ['103', '102', '101'])

    def test_limit_is_bounded_and_invalid_values_fail_before_network(self):
        get = getter(response())
        wikis.fetch('commons', wikis.PLATFORMS['commons']['example_url'], 9000, get)
        self.assertEqual(parse_qs(urlsplit(get.call_args.args[0]).query)['rvlimit'], ['500'])
        for limit in (0, -1, True, 1.5):
            get = Mock()
            with self.assertRaises(ValueError):
                wikis.fetch('commons', wikis.PLATFORMS['commons']['example_url'], limit, get)
            get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
