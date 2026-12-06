"""Shared provider inventory, capture contracts and honest live-check outcomes."""
from collections import Counter
import contextlib
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import catalog, core

_spec = importlib.util.spec_from_file_location('socint_live_checker', Path(__file__).resolve().parents[1] / 'scripts/check_live.py')
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def capture(platform='vimeo', family='video', status='metadata_only', kind='video'):
    url = catalog.definitions()[platform]['example_url']
    return {'platform': platform, 'family': family, 'url': url,
            'source_url': 'https://example.org/api', 'type': kind,
            'items': [{'id': 'source-1', 'url': 'https://example.org/item',
                       'title': 'Source title', 'text': '', 'author': None}],
            'extraction_status': status, 'captured_at': datetime.now(timezone.utc).isoformat()}


class CatalogTests(unittest.TestCase):
    def test_exact_inventory_and_manifest_agree(self):
        definitions = catalog.definitions()
        self.assertEqual(len(definitions), 80)
        self.assertEqual(Counter(d['family'] for d in definitions.values()), {family: 10 for family in catalog.FAMILIES})
        targets = json.loads((Path(__file__).parent / 'expansion_targets.json').read_text())
        self.assertEqual({row['platform']: row['url'] for row in targets},
                         {slug: row['example_url'] for slug, row in definitions.items()})
        for slug, row in definitions.items():
            with self.subTest(platform=slug):
                self.assertEqual(catalog.detect(row['example_url']), slug)
                self.assertTrue(row['coverage'])

    def test_inventory_is_detached_from_module_metadata(self):
        first = catalog.definitions()
        first['vimeo']['domains'].append('attacker.invalid')
        first['vimeo']['name'] = 'Changed'
        second = catalog.definitions()
        self.assertNotIn('attacker.invalid', second['vimeo']['domains'])
        self.assertEqual(second['vimeo']['name'], 'Vimeo')

    def test_detection_does_not_match_host_lookalikes_or_query_text(self):
        for url in ('https://vimeo.com.attacker.invalid/76979871',
                    'https://example.org/?url=https://vimeo.com/76979871',
                    'r/Python', 'file:///etc/hosts'):
            self.assertIsNone(catalog.detect(url))

    def test_capture_validation_rejects_empty_mismatched_and_overlimit_data(self):
        good = capture()
        self.assertIs(catalog.validate_capture('vimeo', good, 1), good)
        for changes in ({'items': []}, {'platform': 'ted'}, {'family': 'social'},
                        {'extraction_status': ''}, {'extraction_status': 'credentials_required'},
                        {'items': good['items'] * 2},
                        {'items': [{'id': 'source-1'}]}, {'items': ['invalid']}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                catalog.validate_capture('vimeo', dict(good, **changes), 1)

    def test_credentials_cannot_be_embedded_in_captured_urls(self):
        for key in ('url', 'source_url'):
            for url in ('https://user:fixture-secret@example.org',
                        'https://example.org/?access_token=fixture-secret',
                        'https://example.org/#access_token=fixture-secret',
                        'https://example.org/#/route?token=fixture-secret',
                        'javascript:alert(1)'):
                with self.subTest(key=key, url=url), self.assertRaises(ValueError) as caught:
                    catalog.validate_capture('vimeo', dict(capture(), **{key: url}))
                self.assertNotIn('fixture-secret', str(caught.exception))
        bad = capture()
        bad['items'][0]['url'] = 'data:text/html,invalid'
        with self.assertRaises(ValueError):
            catalog.validate_capture('vimeo', bad)

    def test_fragment_credentials_rejected_before_fetching_or_exporting(self):
        with patch.object(catalog, 'fetch_blog') as get:
            with self.assertRaises(ValueError):
                catalog.fetch('wordpress', 'https://example.org/#access_token=fixture-secret', 1, object())
        get.assert_not_called()
        self.assertIsNotNone(catalog._safe_http_url('https://matrix.to/#/%23room:example.org'))
        self.assertIsNotNone(catalog._safe_http_url('https://en.wiktionary.org/wiki/test#English'))

    def test_renotes_and_media_retain_real_source_content(self):
        data = capture('misskey', 'social', 'public_api', 'social_records')
        item = data['items'][0]
        item['title'] = ''
        item['renote_id'] = 'renoted-1'
        with self.assertRaises(ValueError):
            catalog.validate_capture('misskey', data)
        item['renote'] = {'id': 'renoted-1', 'url': 'https://example.org/note', 'text': 'Actual nested source text'}
        catalog.validate_capture('misskey', data)
        item.pop('renote')
        item['attachments'] = [{'id': 'image-1', 'url': 'https://example.org/photo.png'}]
        catalog.validate_capture('misskey', data)
        item['attachments'][0]['url'] = 'https://example.org/photo.png#access_token=fixture-secret'
        with self.assertRaises(ValueError):
            catalog.validate_capture('misskey', data)

    def test_fetch_routes_then_checks_provider_result(self):
        module = catalog._modules()['video']
        with patch.object(module, 'fetch', return_value=capture()) as fetch:
            result = catalog.fetch('vimeo', 'https://vimeo.com/76979871', 1, object())
        self.assertEqual(result['platform'], 'vimeo')
        self.assertEqual(fetch.call_args.args[:3], ('vimeo', 'https://vimeo.com/76979871', 1))
        with patch.object(module, 'fetch', return_value=dict(capture(), items=[])):
            with self.assertRaises(ValueError):
                catalog.fetch('vimeo', 'https://vimeo.com/76979871', 1, object())


class LiveCheckerTests(unittest.TestCase):
    def test_exact_record_expectations_reject_broader_live_and_reused_captures(self):
        for ids, expected_exit in ((['source-1'], 0), (['source-1', 'unrelated'], 1)):
            for reuse in (False, True):
                with self.subTest(ids=ids, reuse=reuse), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    data = capture()
                    data['items'] = [dict(data['items'][0], id=value) for value in ids]
                    data = core.seal_evidence(data)
                    source = root / 'receipt.json'
                    source.write_text(json.dumps(data))
                    manifest = root / 'targets.json'
                    manifest.write_text(json.dumps([{'name': 'vimeo', 'platform': 'vimeo',
                                                    'url': data['url'], 'expected_ids': ['source-1']}]))
                    output = root / 'results'
                    argv = ['checker', '--live', '--targets', str(manifest), '--output-dir', str(output)]
                    if reuse:
                        argv += ['--reuse', 'vimeo=' + str(source)]

                    def run(command, **kwargs):
                        Path(command[-1]).write_text(json.dumps(data))
                        return checker.subprocess.CompletedProcess(command, 0, '', '')

                    with patch.object(sys, 'argv', argv), patch.object(checker.subprocess, 'run', side_effect=run) as execute, contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(checker.main(), expected_exit)
                    self.assertEqual(execute.call_count, 0 if reuse else 1)
                    row = json.loads((output / 'summary.json').read_text())['results'][0]
                    self.assertEqual(row['status'], 'metadata_only' if expected_exit == 0 else 'failed')
                    if expected_exit:
                        self.assertNotIn('merkle_root', row)
                        self.assertIn('expected_ids', row['diagnostic'])

    def test_invalid_exact_record_expectations_fail_before_request(self):
        for ids in ([], 'source-1', ['duplicate', 'duplicate'], [None], ['a', 'b', 'c', 'd']):
            with self.subTest(ids=ids), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                manifest = root / 'targets.json'
                manifest.write_text(json.dumps([{'name': 'vimeo', 'platform': 'vimeo',
                                                'url': capture()['url'], 'expected_ids': ids}]))
                argv = ['checker', '--live', '--targets', str(manifest), '--output-dir', str(root / 'out')]
                with patch.object(sys, 'argv', argv), patch.object(checker.subprocess, 'run') as run, contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        checker.main()
                    self.assertEqual(caught.exception.code, 2)
                    run.assert_not_called()
                self.assertFalse((root / 'out').exists())

    def test_seal_and_scope_are_checked(self):
        metadata = core.seal_evidence(capture())
        self.assertEqual(checker.assess('vimeo', metadata, 3), 'metadata_only')
        directory = core.seal_evidence(capture('matrix', 'messaging', kind='room_directory'))
        self.assertEqual(checker.assess('matrix', directory, 3), 'directory_only')
        metadata['items'][0]['title'] = 'Tampered'
        with self.assertRaises(ValueError):
            checker.assess('vimeo', metadata)

    def test_missing_credentials_and_rate_limits_remain_failures(self):
        self.assertEqual(checker.failure_status('[!] credentials_required: SOCINT_SLACK_TOKEN'), 'credentials_required')
        self.assertEqual(checker.failure_status('[!] REDDIT_ACCESS_TOKEN missing'), 'credentials_required')
        self.assertEqual(checker.failure_status('HTTP 429 Retry-After: 60'), 'rate_limited')
        self.assertNotIn('credentials_required', checker.SUCCESS_STATUSES)
        self.assertNotIn('rate_limited', checker.SUCCESS_STATUSES)

    def test_reused_capture_keeps_original_time_and_does_not_call_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = core.seal_evidence(capture())
            source = root / 'receipt.json'
            source.write_text(json.dumps(data))
            target = {'name': 'vimeo', 'platform': 'vimeo', 'url': data['url']}
            manifest = root / 'targets.json'
            manifest.write_text(json.dumps([target]))
            output = root / 'results'
            argv = ['checker', '--live', '--targets', str(manifest), '--output-dir', str(output),
                    '--reuse', 'vimeo=' + str(source)]
            with patch.object(sys, 'argv', argv), patch.object(checker.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(checker.main(), 0)
            run.assert_not_called()
            row = json.loads((output / 'summary.json').read_text())['results'][0]
            self.assertEqual(row['evidence_origin'], 'reused_capture')
            self.assertEqual(row['captured_at'], data['captured_at'])
            self.assertEqual(row['merkle_root'], data['merkle_seal']['merkle_root'])

    def test_reuse_rejects_stale_or_wrong_target_without_fallback_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'receipt.json'
            data = capture()
            target = {'name': 'vimeo', 'platform': 'vimeo', 'url': data['url']}
            stale = deepcopy(data)
            stale['captured_at'] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            source.write_text(json.dumps(core.seal_evidence(stale)))
            with self.assertRaises(ValueError):
                checker.reused_capture(source, target, 3, 3600)
            source.write_text(json.dumps(core.seal_evidence(data)))
            with self.assertRaises(ValueError):
                checker.reused_capture(source, dict(target, url='https://vimeo.com/other'), 3, 3600)

    def test_checker_returns_nonzero_for_auth_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'targets.json'
            manifest.write_text(json.dumps([{'name': 'slack', 'platform': 'slack', 'url': 'https://slack.com/api/conversations.history'}]))
            argv = ['checker', '--live', '--targets', str(manifest), '--output-dir', str(root / 'results')]
            process = checker.subprocess.CompletedProcess([], 1, '', 'credentials_required: SOCINT_SLACK_TOKEN')
            with patch.object(sys, 'argv', argv), patch.object(checker.subprocess, 'run', return_value=process), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(checker.main(), 1)
            row = json.loads((root / 'results/summary.json').read_text())['results'][0]
            self.assertEqual(row['status'], 'credentials_required')
            self.assertNotIn('merkle_root', row)


if __name__ == '__main__':
    unittest.main()
