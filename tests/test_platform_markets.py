"""Synthetic market fixtures: target identity, units, limits and failure handling."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import platform_markets as markets


FIXTURES = {
    'kalshi': {'markets': [{'ticker': 'KX-TEST', 'title': 'A test event?', 'yes_bid_dollars': '0.0000', 'volume_fp': '0.00', 'created_time': '2026-12-05T00:00:00Z'}]},
    'metaculus': {'results': [{'id': 42, 'title': 'A forecast?', 'question': {'type': 'binary', 'description': 'Forecast description', 'aggregations': {'recency_weighted': {'latest': None}}}}]},
    'predictit': {'markets': [{'id': 7, 'name': 'An election?', 'contracts': [{'id': 8, 'name': 'A candidate', 'lastTradePrice': 0.0}], 'url': 'https://www.predictit.org/markets/detail/7/test'}]},
    'limitless': {'data': [{'id': 9, 'title': 'An event?', 'slug': 'test', 'description': '<p>Resolution rule</p>', 'prices': [0.0, 1.0], 'volumeFormatted': '0.000000'}]},
    'coingecko': [{'id': 'bitcoin', 'name': 'Bitcoin', 'symbol': 'btc', 'current_price': 0, 'last_updated': '2026-12-05T00:00:00Z'}],
    'coinbase': {'data': {'base': 'BTC', 'currency': 'USD', 'amount': '0.0'}},
    'kraken': {'error': [], 'result': {'XXBTZUSD': {'c': ['0.0', '1'], 'a': ['1', '1'], 'b': ['0', '1']}}},
    'binance': {'symbol': 'BTCUSDT', 'lastPrice': '0.0', 'closeTime': 0},
    'bitstamp': {'last': '0.0', 'timestamp': '0'},
    'deribit': {'jsonrpc': '2.0', 'result': {'instrument_name': 'BTC-PERPETUAL', 'last_price': 0, 'timestamp': 0}},
}


class MarketPlatformTests(unittest.TestCase):
    def capture(self, platform, payload=None, limit=3, url=None):
        get = Mock(return_value=(200, json.dumps(FIXTURES[platform] if payload is None else payload), {}))
        result = markets.fetch(platform, url or markets.PLATFORMS[platform]['example_url'], limit, get)
        return result, get

    def test_ten_distinct_service_adapters_normalize_nonempty_content(self):
        self.assertEqual(len(markets.PLATFORMS), 10)
        for platform in markets.PLATFORMS:
            with self.subTest(platform=platform):
                result, get = self.capture(platform)
                self.assertEqual(result['platform'], platform)
                self.assertEqual(result['family'], 'markets')
                self.assertEqual(result['total_items'], 1)
                self.assertTrue(result['items'][0]['id'])
                self.assertTrue(result['items'][0]['url'].startswith('https://'))
                self.assertTrue(result['items'][0]['title'])
                self.assertEqual(get.call_count, 1)
                self.assertNotIn('method', get.call_args.kwargs)

    def test_market_kinds_do_not_turn_asset_prices_into_probabilities(self):
        for platform in ('coingecko', 'coinbase', 'kraken', 'binance', 'bitstamp', 'deribit'):
            with self.subTest(platform=platform):
                result, _ = self.capture(platform)
                item = result['items'][0]
                self.assertEqual(item['market_kind'], 'asset_quote')
                self.assertNotIn('probability', item)
                self.assertIn(item['price'], (0, '0.0'))
                self.assertIsNone(item['created_at'])

    def test_prediction_prices_and_missing_forecasts_are_not_invented(self):
        kalshi, _ = self.capture('kalshi')
        self.assertEqual(kalshi['items'][0]['metrics']['yes_bid_dollars'], '0.0000')
        self.assertIsNone(kalshi['items'][0]['metrics']['last_price_dollars'])
        metaculus, _ = self.capture('metaculus')
        self.assertIsNone(metaculus['items'][0]['forecast'])
        limitless, _ = self.capture('limitless')
        self.assertEqual(limitless['items'][0]['outcome_prices'], [0.0, 1.0])
        self.assertEqual(limitless['items'][0]['text'], 'Resolution rule')

    def test_metaculus_query_filters_out_news_posts(self):
        payload = {'results': [{'id': 1, 'title': 'A platform announcement', 'question': None}, FIXTURES['metaculus']['results'][0]]}
        result, get = self.capture('metaculus', payload)
        self.assertEqual([x['id'] for x in result['items']], ['42'])
        self.assertIn('forecast_type=binary', get.call_args.args[0])
        self.assertIn('limit=3', get.call_args.args[0])

    def test_collection_and_contract_limits_are_honored(self):
        payload = {'markets': [dict(FIXTURES['predictit']['markets'][0], id=i, contracts=[{'id': j} for j in range(10)]) for i in range(1, 10)]}
        result, _ = self.capture('predictit', payload, limit=2)
        self.assertEqual(len(result['items']), 2)
        self.assertEqual(len(result['items'][0]['contracts']), 2)
        self.assertEqual(result['items'][0]['total_contracts'], 10)

    def test_empty_error_and_wrong_shapes_never_succeed(self):
        for platform in markets.PLATFORMS:
            for payload in ({}, {'error': 'forbidden'}, {'errors': ['denied']}, []):
                with self.subTest(platform=platform, payload=payload), self.assertRaises((ValueError, TypeError)):
                    self.capture(platform, payload)

    def test_instrument_mismatch_fails(self):
        for platform, payload in [('coinbase', {'data': {'base': 'ETH', 'currency': 'USD', 'amount': '10'}}),
                                  ('binance', {'symbol': 'ETHUSDT', 'lastPrice': '10'}),
                                  ('deribit', {'result': {'instrument_name': 'ETH-PERPETUAL', 'last_price': 10}})]:
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                self.capture(platform, payload)

    def test_transport_failure_has_no_mirror_or_fake_success(self):
        get = Mock(side_effect=RuntimeError('HTTP 429'))
        with self.assertRaisesRegex(RuntimeError, '429'):
            markets.fetch('kalshi', markets.PLATFORMS['kalshi']['example_url'], 3, get)
        self.assertEqual(get.call_count, 1)

    def test_target_validation_blocks_lookalikes_and_embedded_credentials(self):
        for url in ('https://api.kraken.com.evil.example?pair=XBTUSD',
                    'https://user:secret@api.kraken.com/0/public/Ticker?pair=XBTUSD',
                    'https://api.kraken.com/0/public/Ticker?pair=XBTUSD&api_key=secret',
                    'file:///api.kraken.com?pair=XBTUSD'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                markets.fetch('kraken', url, 3, Mock())
        self.assertIsNone(markets.detect('https://example.org/coinbase.com'))

    def test_non_market_endpoints_are_rejected_without_a_request(self):
        get = Mock()
        with self.assertRaises(ValueError):
            markets.fetch('binance', 'https://api.binance.com/api/v3/order?symbol=BTCUSDT', 3, get)
        get.assert_not_called()
        _, get = self.capture('kalshi')
        self.assertTrue(get.call_args.args[0].startswith('https://external-api.kalshi.com/trade-api/v2/markets?'))

    def test_coin_api_key_is_only_a_header(self):
        with patch.dict(markets.os.environ, {'SOCINT_COINGECKO_API_KEY': 'fixture-secret'}):
            result, get = self.capture('coingecko')
        self.assertEqual(get.call_args.kwargs['headers']['x-cg-demo-api-key'], 'fixture-secret')
        self.assertNotIn('fixture-secret', json.dumps(result))
        self.assertNotIn('fixture-secret', get.call_args.args[0])

    def test_upstream_timestamps_are_distinct_from_capture_time(self):
        for platform in ('binance', 'bitstamp', 'deribit'):
            with self.subTest(platform=platform):
                result, _ = self.capture(platform)
                self.assertEqual(result['items'][0]['updated_at'], '1970-01-01T00:00:00+00:00')
        result, _ = self.capture('coinbase')
        self.assertIsNone(result['items'][0]['updated_at'])


if __name__ == '__main__':
    unittest.main()
