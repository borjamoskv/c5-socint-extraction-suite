"""Read-only prediction, forecast and asset-market data integrations.

Exchange quotes are deliberately not normalized into event probabilities.
"""
from datetime import datetime, timezone
import json
import math
import os
import re
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from .feeds import _plain


def _spec(name, domains, example_url, docs_url, coverage):
    return dict(name=name, family='markets', domains=domains, example_url=example_url,
                docs_url=docs_url, access='public', coverage=coverage)


PLATFORMS = {
    'kalshi': _spec('Kalshi', ['kalshi.com'],
        'https://external-api.kalshi.com/trade-api/v2/markets?status=open',
        'https://docs.kalshi.com/getting_started/quick_start_market_data',
        'Public prediction contracts, prices and resolution rules; no orders or account data.'),
    'metaculus': _spec('Metaculus', ['metaculus.com'],
        'https://www.metaculus.com/api/posts/?forecast_type=binary',
        'https://www.metaculus.com/api/',
        'Public forecasting questions and supplied aggregates; unrevealed aggregates remain absent.'),
    'predictit': _spec('PredictIt', ['predictit.org'],
        'https://www.predictit.org/api/marketdata/all/',
        'https://www.predictit.org/support/faq',
        'Public prediction markets and contract quotes; bounded local subset of the public catalogue.'),
    'limitless': _spec('Limitless', ['limitless.exchange'],
        'https://api.limitless.exchange/markets/active',
        'https://academy.limitless.exchange/academies/api_academy/04_Markets.html',
        'Public prediction market descriptions and supplied outcome prices; no wallet operations.'),
    'coingecko': _spec('CoinGecko', ['coingecko.com'],
        'https://www.coingecko.com/en/coins/bitcoin',
        'https://docs.coingecko.com/reference/coins-markets',
        'Aggregated asset price/capitalization snapshots, not event probabilities.'),
    'coinbase': _spec('Coinbase', ['coinbase.com'],
        'https://api.coinbase.com/v2/prices/BTC-USD/spot',
        'https://docs.cdp.coinbase.com/coinbase-app/track-apis/prices',
        'Public spot price for a supplied currency pair, not event probabilities.'),
    'kraken': _spec('Kraken', ['kraken.com'],
        'https://api.kraken.com/0/public/Ticker?pair=XBTUSD',
        'https://docs.kraken.com/api-reference/market-data/get-ticker-information',
        'Public asset-pair ticker snapshot, not event probabilities.'),
    'binance': _spec('Binance', ['binance.com'],
        'https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT',
        'https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints',
        'Public 24-hour asset ticker, subject to regional availability; not event probabilities.'),
    'bitstamp': _spec('Bitstamp', ['bitstamp.net'],
        'https://www.bitstamp.net/api/v2/ticker/btcusd/',
        'https://www.bitstamp.net/api/',
        'Public asset-pair ticker, not event probabilities.'),
    'deribit': _spec('Deribit', ['deribit.com'],
        'https://www.deribit.com/api/v2/public/ticker?instrument_name=BTC-PERPETUAL',
        'https://docs.deribit.com/api-reference/market-data/public-ticker',
        'Public derivative ticker with upstream timestamps and delayed fields; not event probabilities.'),
}


def detect(url):
    host = (urlsplit(url).hostname or '').lower()
    return next((key for key, spec in PLATFORMS.items()
                 if any(host == d or host.endswith('.' + d) for d in spec['domains'])), None)


def _identifier(value, label, pattern=r'[A-Za-z0-9._-]+'):
    if not value or not re.fullmatch(pattern, value):
        raise ValueError(f'Provide a valid {label}')
    return value


def _epoch(value, milliseconds=False):
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(float(value) / (1000 if milliseconds else 1), timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def _numeric(value):
    try:
        return value is not None and not isinstance(value, bool) and math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _item(identity, url, title, text='', author=None, created_at=None, **extra):
    return dict(id=str(identity), url=url, title=title, text=text or '', author=author,
                created_at=created_at, **extra)


def _json(get, source, headers=None):
    _, body, _ = get(source, headers=headers or {})
    data = json.loads(body)
    if not isinstance(data, (dict, list)):
        raise ValueError('Market API returned neither an object nor a list')
    if isinstance(data, dict) and (data.get('error') or data.get('errors') or
                                  (isinstance(data.get('code'), int) and data['code'] < 0)):
        raise ValueError('Market API returned an error payload')
    return data


def _endpoint(platform, parsed, limit):
    query = parse_qs(parsed.query)
    path = parsed.path.rstrip('/')
    if platform == 'kalshi':
        base = 'https://external-api.kalshi.com/trade-api/v2/markets'
        match = re.fullmatch(r'(?:/trade-api/v2)?/markets/([^/]+)', path)
        if match:
            return base + '/' + quote(_identifier(match[1], 'market ticker'), safe=''), None
        if path not in ('', '/markets', '/trade-api/v2/markets'):
            raise ValueError('Use a Kalshi market API URL, or /markets with tickers=...')
        params = dict(limit=min(limit, 200), status=query.get('status', ['open'])[0], mve_filter='exclude')
        if query.get('tickers'):
            params['tickers'] = _identifier(query['tickers'][0], 'ticker list', r'[A-Za-z0-9,._-]+')
        return base + '?' + urlencode(params), None
    if platform == 'metaculus':
        match = re.match(r'^/(?:questions|api/posts)/(\d+)(?:/|$)', parsed.path)
        base = 'https://www.metaculus.com/api/posts/'
        if match:
            return base + match[1] + '/', None
        if path not in ('', '/questions', '/api/posts'):
            raise ValueError('Use a Metaculus question URL or public posts API URL')
        forecast = query.get('forecast_type', ['binary'])[0]
        if forecast not in ('binary', 'numeric', 'date', 'multiple_choice'):
            raise ValueError('Unsupported Metaculus forecast_type')
        return base + '?' + urlencode(dict(limit=min(limit, 100), forecast_type=forecast, order_by='-published_at')), None
    if platform == 'predictit':
        match = re.match(r'^/(?:markets/detail|api/marketdata/markets)/(\d+)(?:/|$)', parsed.path)
        base = 'https://www.predictit.org/api/marketdata/'
        if match:
            return base + 'markets/' + match[1], None
        if path not in ('', '/markets', '/api/marketdata/all'):
            raise ValueError('Use a PredictIt market URL or public all-markets API URL')
        return base + 'all/', None
    if platform == 'limitless':
        match = re.fullmatch(r'/markets/([^/]+)', path)
        base = 'https://api.limitless.exchange/markets/'
        if match and match[1] != 'active':
            return base + quote(_identifier(match[1], 'market slug'), safe=''), None
        if path not in ('', '/markets', '/markets/active'):
            raise ValueError('Use a Limitless /markets/<slug> or active-markets API URL')
        return base + 'active?' + urlencode(dict(limit=min(limit, 25), page=1)), None
    if platform == 'coingecko':
        match = re.fullmatch(r'/(?:[a-z]{2}/)?coins/([^/]+)', path)
        ids = match[1] if match else query.get('ids', [''])[0]
        if not match and path not in ('', '/en', '/api/v3/coins/markets'):
            raise ValueError('Use a CoinGecko coin URL or coins/markets API URL')
        currency = _identifier(query.get('vs_currency', ['usd'])[0].lower(), 'quote currency', r'[a-z0-9]+')
        params = dict(vs_currency=currency, per_page=min(limit, 250), page=1)
        if ids:
            params['ids'] = _identifier(ids, 'coin ID list', r'[A-Za-z0-9,_-]+')
        return 'https://api.coingecko.com/api/v3/coins/markets?' + urlencode(params), currency
    if platform == 'coinbase':
        match = re.fullmatch(r'/v2/prices/([A-Za-z0-9]+-[A-Za-z0-9]+)/spot', path)
        if not match and path:
            raise ValueError('Use the public Coinbase spot-price API URL')
        pair = match[1] if match else query.get('pair', [''])[0]
        pair = _identifier(pair.upper(), 'currency pair such as BTC-USD', r'[A-Z0-9]+-[A-Z0-9]+')
        return 'https://api.coinbase.com/v2/prices/' + pair + '/spot', pair
    if platform == 'kraken':
        if path not in ('', '/0/public/Ticker'):
            raise ValueError('Use the public Kraken Ticker API URL')
        pair = _identifier(query.get('pair', [''])[0].upper(), 'Kraken pair', r'[A-Z0-9.]+')
        return 'https://api.kraken.com/0/public/Ticker?' + urlencode(dict(pair=pair)), pair
    if platform == 'binance':
        if path not in ('', '/api/v3/ticker/24hr') and not re.fullmatch(r'/en/trade/[A-Za-z0-9_]+', path):
            raise ValueError('Use a Binance trade-page URL or public 24-hour ticker API URL')
        symbol = query.get('symbol', [''])[0].upper()
        if not symbol and path.startswith('/en/trade/'):
            symbol = path.split('/')[-1].replace('_', '').upper()
        symbol = _identifier(symbol, 'Binance symbol', r'[A-Z0-9]+')
        return 'https://api.binance.com/api/v3/ticker/24hr?' + urlencode(dict(symbol=symbol)), symbol
    if platform == 'bitstamp':
        match = re.fullmatch(r'/api/v2/ticker/([a-z0-9]+)', path)
        if not match and path:
            raise ValueError('Use the public Bitstamp ticker API URL')
        pair = match[1] if match else query.get('pair', [''])[0].lower()
        pair = _identifier(pair, 'Bitstamp pair', r'[a-z0-9]+')
        return 'https://www.bitstamp.net/api/v2/ticker/' + pair + '/', pair
    if path not in ('', '/api/v2/public/ticker'):
        raise ValueError('Use the public Deribit ticker API URL')
    instrument = _identifier(query.get('instrument_name', [''])[0].upper(), 'Deribit instrument', r'[A-Z0-9_.-]+')
    return 'https://www.deribit.com/api/v2/public/ticker?' + urlencode(dict(instrument_name=instrument)), instrument


def _normalize(platform, data, source, symbol, limit):
    if platform != 'coingecko' and not isinstance(data, dict):
        raise ValueError('Market API returned an unexpected response shape')
    items = []
    if platform == 'kalshi':
        rows = data.get('markets') if isinstance(data, dict) else None
        if rows is None and isinstance(data, dict) and isinstance(data.get('market'), dict):
            rows = [data['market']]
        for row in rows or []:
            if row.get('ticker') and row.get('title'):
                metrics = {k: row.get(k) for k in ('yes_bid_dollars', 'yes_ask_dollars', 'last_price_dollars', 'volume_fp', 'open_interest_fp', 'status', 'result')}
                items.append(_item(row['ticker'], 'https://external-api.kalshi.com/trade-api/v2/markets/' + quote(row['ticker'], safe=''), row['title'],
                                   '\n'.join(filter(None, (row.get('rules_primary'), row.get('rules_secondary')))),
                                   created_at=row.get('created_time'), updated_at=row.get('updated_time'),
                                   market_kind='prediction_contract', metrics=metrics))
    elif platform == 'metaculus':
        rows = data.get('results', [data]) if isinstance(data, dict) else []
        for row in rows:
            question = row.get('question')
            if not isinstance(question, dict) or not row.get('id') or not row.get('title'):
                continue
            aggregate = (question.get('aggregations') or {}).get('recency_weighted') or {}
            items.append(_item(row['id'], f"https://www.metaculus.com/questions/{row['id']}/", row['title'],
                               question.get('description'), row.get('author_username'), row.get('created_at'),
                               market_kind='forecast_question', question_type=question.get('type'),
                               resolution_criteria=question.get('resolution_criteria'), forecast=aggregate.get('latest'),
                               status=question.get('status')))
    elif platform == 'predictit':
        rows = data.get('markets', [data]) if isinstance(data, dict) else []
        for row in rows:
            if row.get('id') and row.get('name') and isinstance(row.get('contracts'), list):
                contracts = [{k: contract.get(k) for k in ('id', 'name', 'status', 'lastTradePrice', 'bestBuyYesCost', 'bestBuyNoCost', 'bestSellYesCost', 'bestSellNoCost')}
                             for contract in row['contracts'][:limit]]
                items.append(_item(row['id'], row.get('url') or source, row['name'],
                                   market_kind='prediction_contract', updated_at=row.get('timeStamp'),
                                   contracts=contracts, total_contracts=len(row['contracts'])))
    elif platform == 'limitless':
        rows = data.get('data', [data]) if isinstance(data, dict) else data
        if isinstance(rows, dict):
            rows = [rows]
        for row in rows or []:
            if row.get('id') and row.get('title'):
                creator = row.get('creator') or {}
                items.append(_item(row['id'], 'https://limitless.exchange/markets/' + quote(row.get('slug') or str(row['id']), safe=''),
                                   row['title'], _plain(row.get('description') or ''), creator.get('name'), row.get('createdAt'),
                                   market_kind='prediction_contract', outcome_prices=row.get('prices'),
                                   volume=row.get('volumeFormatted'), status=row.get('status')))
    elif platform == 'coingecko':
        for row in data if isinstance(data, list) else []:
            if row.get('id') and row.get('name') and _numeric(row.get('current_price')):
                items.append(_item(row['id'], 'https://www.coingecko.com/en/coins/' + quote(row['id'], safe=''), row['name'],
                                   market_kind='asset_quote', symbol=row.get('symbol'), quote_currency=symbol,
                                   updated_at=row.get('last_updated'), price=row['current_price'],
                                   market_cap=row.get('market_cap'), volume_24h=row.get('total_volume')))
    else:
        row = data
        updated = None
        if platform == 'coinbase':
            row = data.get('data', {})
            if not isinstance(row, dict) or (row.get('base'), row.get('currency')) != tuple(symbol.split('-')):
                raise ValueError('Coinbase returned a different currency pair')
            price = row.get('amount')
            details = dict(base=row.get('base'), quote_currency=row.get('currency'))
        elif platform == 'kraken':
            result = data.get('result', {})
            if not isinstance(result, dict) or len(result) != 1:
                raise ValueError('Expected exactly one Kraken ticker')
            actual_symbol, row = next(iter(result.items()))
            price = (row.get('c') or [None])[0]
            details = dict(upstream_symbol=actual_symbol, bid=(row.get('b') or [None])[0], ask=(row.get('a') or [None])[0], volume=row.get('v'))
        elif platform == 'binance':
            price = row.get('lastPrice')
            if row.get('symbol') != symbol:
                raise ValueError('Binance returned a different symbol')
            updated = _epoch(row.get('closeTime'), milliseconds=True)
            details = dict(bid=row.get('bidPrice'), ask=row.get('askPrice'), volume_24h=row.get('volume'), quote_volume_24h=row.get('quoteVolume'))
        elif platform == 'bitstamp':
            price = row.get('last')
            updated = _epoch(row.get('timestamp'))
            details = dict(bid=row.get('bid'), ask=row.get('ask'), volume_24h=row.get('volume'))
        else:
            row = data.get('result', {})
            if row.get('instrument_name') != symbol:
                raise ValueError('Deribit returned a different instrument')
            price = row.get('last_price')
            updated = _epoch(row.get('timestamp'), milliseconds=True)
            details = dict(mark_price=row.get('mark_price'), bid=row.get('best_bid_price'), ask=row.get('best_ask_price'),
                           open_interest=row.get('open_interest'), statistics=row.get('stats'),
                           timing_note='Some Deribit volume and open-interest fields have delayed publication; consult source documentation.')
        if _numeric(price):
            items.append(_item(symbol, source, symbol, market_kind='asset_quote', price=price, updated_at=updated, **details))
    return items[:limit]


def fetch(platform, url, limit, get):
    """Fetch one bounded public snapshot. No trading or authentication endpoints."""
    if platform not in PLATFORMS or limit < 1:
        raise ValueError('Unknown market platform or invalid limit')
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or detect(url) != platform:
        raise ValueError('Use a public URL for the selected market platform without credentials')
    credential_fields = {'token', 'access_token', 'api_key', 'apikey', 'api-key', 'secret', 'signature', 'password'}
    if any(key.lower() in credential_fields for key in parse_qs(parsed.query)):
        raise ValueError('Supply credentials through supported environment variables, not URL parameters')
    source, symbol = _endpoint(platform, parsed, limit)
    headers = {}
    if platform == 'coingecko' and os.environ.get('SOCINT_COINGECKO_API_KEY'):
        headers['x-cg-demo-api-key'] = os.environ['SOCINT_COINGECKO_API_KEY']
    data = _json(get, source, headers)
    items = _normalize(platform, data, source, symbol, limit)
    if not items:
        raise ValueError('Market API returned no usable records for the requested target')
    text = '\n\n'.join(item['title'] + '\n' + item['text'] for item in items)
    return dict(platform=platform, family='markets', type='market_snapshot', url=url,
                source_url=source, items=items, total_items=len(items), text=text, content=text,
                extraction_status='public_api', coverage=PLATFORMS[platform]['coverage'])
