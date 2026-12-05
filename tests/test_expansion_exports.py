"""Complete structured exports and source-author attribution for new records."""
import copy
import csv
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import core


def quote_capture():
    return {'platform': 'coinbase', 'family': 'markets', 'type': 'market_snapshot',
            'url': 'https://api.coinbase.com/v2/prices/BTC-USD/spot',
            'source_url': 'https://api.coinbase.com/v2/prices/BTC-USD/spot',
            'text': 'BTC-USD', 'extraction_status': 'public_api',
            'coverage': 'Public asset price; no event probability.',
            'items': [{'id': 'BTC-USD', 'title': 'BTC-USD', 'text': '',
                       'url': 'https://api.coinbase.com/v2/prices/BTC-USD/spot',
                       'author': None, 'created_at': None, 'price': '45515.065',
                       'updated_at': '2026-12-05T00:01:00Z', 'quote_currency': 'USD'}]}


class ExpansionExportTests(unittest.TestCase):
    def test_markdown_retains_quote_and_update_time(self):
        data = quote_capture()
        report = core.generate_markdown_report(data)
        self.assertIn('"price": "45515.065"', report)
        self.assertIn('2026-12-05T00:01:00Z', report)
        self.assertIn('"quote_currency": "USD"', report)
        self.assertIn('"extraction_status": "public_api"', report)

    def test_markdown_preserves_nested_contract_values_and_zero(self):
        data = quote_capture()
        data['platform'] = 'predictit'
        data['items'][0]['contracts'] = [{'id': 42, 'lastTradePrice': 0.0, 'bestBuyYesCost': 0.01}]
        report = core.generate_markdown_report(data)
        self.assertIn('"lastTradePrice": 0.0', report)
        self.assertIn('"bestBuyYesCost": 0.01', report)

    def test_csv_retains_all_records_as_json_and_exposes_scope(self):
        data = quote_capture()
        data['content_scope'] = 'asset_quote'
        rows = list(csv.DictReader(io.StringIO(core.generate_csv_report([data]))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0]['records_json']), data['items'])
        self.assertEqual(rows[0]['extraction_status'], 'public_api')
        self.assertEqual(rows[0]['content_scope'], 'asset_quote')
        self.assertEqual(rows[0]['coverage'], data['coverage'])
        self.assertEqual(rows[0]['author'], '')
        self.assertEqual(rows[0]['total_comments'], '')

    def test_csv_keeps_original_legacy_columns_and_mixed_batches(self):
        legacy = {'platform': 'hackernews', 'url': 'https://news.ycombinator.com/item?id=1',
                  'author': 'reader', 'text': 'Legacy content'}
        columns = ['platform', 'url', 'author', 'extracted_at', 'epistemic_snr',
                   'astroturf_risk', 'total_comments', 'content_preview']
        reader = csv.DictReader(io.StringIO(core.generate_csv_report([legacy])))
        self.assertEqual(reader.fieldnames, columns)
        reader = csv.DictReader(io.StringIO(core.generate_csv_report([legacy, quote_capture()])))
        self.assertEqual(reader.fieldnames[:len(columns)], columns)
        first, second = list(reader)
        self.assertEqual(first['records_json'], '')
        self.assertEqual(json.loads(second['records_json'])[0]['price'], '45515.065')

    def test_metadata_and_directory_limitations_are_visible(self):
        data = quote_capture()
        data.update(platform='matrix', family='messaging', type='room_directory',
                    extraction_status='metadata_only', coverage='Room directory only, no messages.')
        markdown = core.generate_markdown_report(data)
        self.assertIn('room_directory', markdown)
        self.assertIn('metadata_only', markdown)
        row = next(csv.DictReader(io.StringIO(core.generate_csv_report([data]))))
        self.assertEqual(row['extraction_status'], 'metadata_only')
        self.assertEqual(row['coverage'], data['coverage'])

    def test_markdown_embedded_html_and_fences_remain_indented(self):
        data = quote_capture()
        data['items'][0]['title'] = '<script>alert(1)</script>\n```\n# injected'
        data['items'][0]['text'] = '```\n![tracker](https://example.org/pixel)\n<script>bad</script>'
        report = core.generate_markdown_report(data)
        for line in report.splitlines():
            if any(marker in line for marker in ('<script>', '```', '# injected', '![tracker]')):
                self.assertTrue(line.startswith('    '), line)

    def test_csv_protects_display_preview_without_altering_source_records(self):
        data = quote_capture()
        data['text'] = '=HYPERLINK("https://example.org", "click")'
        data['items'][0]['text'] = data['text']
        row = next(csv.DictReader(io.StringIO(core.generate_csv_report([data]))))
        self.assertTrue(row['content_preview'].startswith("'="))
        self.assertEqual(json.loads(row['records_json'])[0]['text'], data['text'])

    def test_exports_do_not_mutate_or_invalidate_sealed_evidence(self):
        data = core.seal_evidence(quote_capture())
        before = copy.deepcopy(data)
        core.generate_markdown_report(data)
        core.generate_csv_report([data])
        core.ActorNetwork.extract_from_data(data)
        self.assertEqual(before, data)
        self.assertTrue(core.verify_merkle_seal(data))

    def test_network_uses_each_record_author_without_aggregate_edges(self):
        data = {'platform': 'zulip', 'family': 'messaging', 'text': '@bob @dave',
                'items': [{'author': 'alice', 'text': 'Hello @bob https://example.org'},
                          {'author': 'carol', 'text': 'Hello @dave'}]}
        net = core.ActorNetwork.extract_from_data(data)
        edges = {(edge['source'], edge['target'], edge['type']) for edge in net.edges}
        self.assertEqual(edges, {('alice', 'bob', 'mentions'), ('carol', 'dave', 'mentions'),
                                 ('alice', 'domain:example.org', 'references_domain')})
        self.assertNotIn('source_author', net.nodes)

    def test_unknown_record_authors_do_not_create_fabricated_actors(self):
        data = {'platform': 'wordpress', 'family': 'blogs', 'text': '@bob @dave',
                'posts': [{'author': None, 'text': 'Hello @bob'},
                          {'author': '[deleted]', 'text': 'Hello @dave'}]}
        net = core.ActorNetwork.extract_from_data(data)
        self.assertEqual(net.nodes, set())
        self.assertEqual(net.edges, [])

    def test_legacy_network_attribution_is_preserved(self):
        data = {'platform': 'hackernews', 'author': 'alice', 'text': 'Hello @bob',
                'comments': [{'author': 'carol', 'body': 'Hello @dave'}]}
        edges = {(edge['source'], edge['target'], edge['type'])
                 for edge in core.ActorNetwork.extract_from_data(data).edges}
        self.assertEqual(edges, {('alice', 'bob', 'mentions'), ('carol', 'alice', 'replies_to'),
                                 ('carol', 'dave', 'mentions')})


if __name__ == '__main__':
    unittest.main()
