"""Synthetic API contracts covering actual public developer-service responses."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_code as code


def response(data):
    return 200, json.dumps(data), {}


FIXTURES = {
    'gitlab': [{'id': 'sha1', 'web_url': 'https://gitlab.com/group/repo/-/commit/sha1',
                'title': 'Commit', 'message': 'Fix parser', 'author_name': 'Author', 'created_at': '2026-12-05T00:00:00Z'}],
    'bitbucket': {'values': [{'hash': 'sha1', 'message': 'Fix parser', 'date': '2026-12-05T00:00:00Z',
                             'author': {'raw': 'Author <example@example.org>'},
                             'links': {'html': {'href': 'https://bitbucket.org/group/repo/commits/sha1'}}}]},
    'codeberg': [{'sha': 'sha1', 'html_url': 'https://codeberg.org/group/repo/commit/sha1',
                  'commit': {'message': 'Fix parser', 'author': {'name': 'Author', 'date': '2026-12-05T00:00:00Z'}}}],
    'huggingface': [{'id': 'sha1', 'title': 'Commit', 'message': 'Fix parser',
                     'authors': [{'user': 'Author', 'avatar': '/avatar.png'}], 'date': '2026-12-05T00:00:00Z'}],
    'npm': {'name': 'express', 'versions': {'1.0': {'description': 'Package', 'author': {'name': 'Author'}}},
            'time': {'1.0': '2026-12-05T00:00:00Z'}},
    'pypi': {'info': {'name': 'requests', 'author': 'Author', 'summary': 'Package'},
             'releases': {'1.0': [{'filename': 'package.whl', 'upload_time_iso_8601': '2026-12-05T00:00:00Z',
                                    'digests': {'sha256': 'abc'}}]}},
    'cratesio': {'crate': {'id': 'serde'}, 'versions': [{'id': 42, 'num': '1.0', 'description': 'Package',
                 'published_by': {'login': 'Author'}, 'created_at': '2026-12-05T00:00:00Z', 'checksum': 'abc'}]},
    'rubygems': [{'number': '1.0', 'platform': 'ruby', 'summary': 'Package',
                  'authors': 'Author', 'created_at': '2026-12-05T00:00:00Z'}],
    'packagist': {'minified': 'composer/2.0', 'packages': {'monolog/monolog': [
        {'name': 'monolog/monolog', 'version': '1.0', 'description': 'Package',
         'authors': [{'name': 'Author'}], 'time': '2026-12-05T00:00:00Z'}]}},
    'nuget': {'items': [{'items': [{'catalogEntry': {'id': 'Newtonsoft.Json', 'version': '1.0',
               'description': 'Package', 'authors': 'Author', 'published': '2026-12-05T00:00:00Z'}}]}]},
}


class CodePlatformTests(unittest.TestCase):
    def test_ten_distinct_services_normalize_real_response_shapes(self):
        self.assertEqual(len(code.PLATFORMS), 10)
        self.assertEqual(set(code.PLATFORMS), set(FIXTURES))
        self.assertEqual(len({entry['domains'][0] for entry in code.PLATFORMS.values()}), 10)
        for slug, fixture in FIXTURES.items():
            with self.subTest(platform=slug):
                get = Mock(return_value=response(fixture))
                target = code.PLATFORMS[slug]['example_url']
                result = code.fetch(slug, target, 1, get)
                self.assertEqual(result['platform'], slug)
                self.assertEqual(result['family'], 'code')
                self.assertEqual(result['total_items'], 1)
                item = result['items'][0]
                self.assertTrue(item['id'])
                self.assertTrue(item['url'].startswith('https://'))
                self.assertEqual(item['author'], 'Author')
                self.assertEqual(item['created_at'], '2026-12-05T00:00:00Z')
                self.assertNotIn('example@example.org', json.dumps(result))

    def test_invalid_targets_send_no_request(self):
        get = Mock()
        for target in ('https://gitlab.com.evil.example/group/repo',
                       'https://user:secret@gitlab.com/group/repo',
                       'file:///group/repo', 'https://gitlab.com/group/../repo',
                       'https://gitlab.com/group%2Frepo/project', 'https://gitlab.com/group'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                code.fetch('gitlab', target, 3, get)
        get.assert_not_called()

    def test_nested_gitlab_namespace_is_encoded_once(self):
        get = Mock(return_value=response(FIXTURES['gitlab']))
        code.fetch('gitlab', 'https://gitlab.com/group/subgroup/repo/-/commits/main', 3, get)
        self.assertEqual(get.call_args.args[0], 'https://gitlab.com/api/v4/projects/group%2Fsubgroup%2Frepo/repository/commits?per_page=3')

    def test_limit_is_enforced_even_if_provider_ignores_parameter(self):
        get = Mock(return_value=response(FIXTURES['gitlab'] * 5))
        self.assertEqual(len(code.fetch('gitlab', code.PLATFORMS['gitlab']['example_url'], 2, get)['items']), 2)

    def test_empty_invalid_error_and_incomplete_api_data_fail(self):
        for payload in ([], {'error': 'Not found'}, {'html': 'Please log in'},
                        [{'title': 'No identifier', 'web_url': 'https://gitlab.com/group/repo'}]):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                code.fetch('gitlab', code.PLATFORMS['gitlab']['example_url'], 3, Mock(return_value=response(payload)))
        with self.assertRaises(ValueError):
            code.fetch('rubygems', code.PLATFORMS['rubygems']['example_url'], 3,
                       Mock(return_value=response([{'summary': 'No version'}])))

    def test_rate_limit_failure_is_not_retried_or_replaced(self):
        get = Mock(side_effect=RuntimeError('HTTP 429'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            code.fetch('codeberg', code.PLATFORMS['codeberg']['example_url'], 3, get)
        self.assertEqual(get.call_count, 1)

    def test_huggingface_repo_kind_and_author_user_field(self):
        for target, path in [('https://huggingface.co/datasets/org/repo', '/api/datasets/org/repo/'),
                             ('https://huggingface.co/spaces/org/repo', '/api/spaces/org/repo/')]:
            with self.subTest(target=target):
                get = Mock(return_value=response(FIXTURES['huggingface']))
                result = code.fetch('huggingface', target, 3, get)
                self.assertIn(path, get.call_args.args[0])
                self.assertEqual(result['items'][0]['author'], 'Author')

    def test_scoped_npm_packages_keep_namespace_and_order_by_publish_time(self):
        payload = {'name': '@scope/name', 'versions': {'10.0': {'description': 'Old'}, '2.0': {'description': 'New'}},
                   'time': {'10.0': '2024-01-01', '2.0': '2026-01-01'}}
        get = Mock(return_value=response(payload))
        result = code.fetch('npm', 'https://www.npmjs.com/package/@scope/name', 1, get)
        self.assertEqual(get.call_args.args[0], 'https://registry.npmjs.org/@scope%2Fname')
        self.assertEqual(result['items'][0]['version'], '2.0')
        self.assertIsNone(result['items'][0]['author'])

    def test_pypi_skips_empty_releases_and_retains_file_digest(self):
        payload = {'info': {'name': 'Requests'}, 'releases': {'99.0': [], '2.0': [
            {'filename': 'package.whl', 'upload_time_iso_8601': '2026-12-05T00:00:00Z',
             'digests': {'sha256': 'abc'}, 'yanked': False}]}}
        result = code.fetch('pypi', code.PLATFORMS['pypi']['example_url'], 3, Mock(return_value=response(payload)))
        self.assertEqual(result['total_items'], 1)
        self.assertEqual(result['items'][0]['files'][0]['sha256'], 'abc')
        self.assertFalse(result['items'][0]['files'][0]['yanked'])

    def test_packagist_expands_inherited_fields_and_unsets(self):
        payload = {'minified': 'composer/2.0', 'packages': {'monolog/monolog': [
            {'name': 'monolog/monolog', 'version': '3.0', 'description': 'Shared',
             'authors': [{'name': 'Author'}], 'time': '2026-01-01'},
            {'version': '2.0', 'authors': '__unset', 'time': '2025-01-01'}]}}
        result = code.fetch('packagist', code.PLATFORMS['packagist']['example_url'], 2, Mock(return_value=response(payload)))
        self.assertEqual(result['items'][1]['text'], 'Shared')
        self.assertIsNone(result['items'][1]['author'])
        self.assertEqual(result['items'][1]['created_at'], '2025-01-01')

    def test_nuget_fetches_latest_external_page_and_bounds_count(self):
        page_url = 'https://api.nuget.org/v3/registration5-semver1/newtonsoft.json/page/1.0/2.0.json'
        index = {'items': [{'@id': 'https://api.nuget.org/v3/registration5-semver1/newtonsoft.json/page/old.json'},
                           {'@id': page_url}]}
        page = {'items': [{'catalogEntry': {'id': 'Newtonsoft.Json', 'version': version}} for version in ('1.0', '2.0')]}
        get = Mock(side_effect=[response(index), response(page)])
        result = code.fetch('nuget', code.PLATFORMS['nuget']['example_url'], 1, get)
        self.assertEqual(result['items'][0]['version'], '2.0')
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.args[0], page_url)

    def test_nuget_refuses_untrusted_page_urls(self):
        get = Mock(return_value=response({'items': [{'@id': 'https://example.org/capture'}]}))
        with self.assertRaises(ValueError):
            code.fetch('nuget', code.PLATFORMS['nuget']['example_url'], 1, get)
        self.assertEqual(get.call_count, 1)

    def test_unsafe_item_urls_are_errors(self):
        get = Mock(return_value=response([dict(FIXTURES['gitlab'][0], web_url='javascript:alert(1)')]))
        with self.assertRaises(ValueError):
            code.fetch('gitlab', code.PLATFORMS['gitlab']['example_url'], 3, get)


if __name__ == '__main__':
    unittest.main()
