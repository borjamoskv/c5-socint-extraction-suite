# Market-family integrations

Ten additional services implement read-only public data queries. Four provide prediction contracts or forecasting questions; six provide asset-market data. Asset prices are **not event probabilities**, and the adapter never submits orders, connects a wallet, or requests account information.

## Coverage and real-query results

The following module-level calls used the real HTTP transport on December 5, 2026 (Europe/Madrid). The timestamps in the receipts are UTC. Each query requested at most three records. All ten returned nonempty normalized data, and all ten captured documents verified their v2 Merkle seal.

| Platform | Kind | Target | Records | Result |
| --- | --- | --- | --- | --- |
| Kalshi | prediction_contract | [https://external-api.kalshi.com/trade-api/v2/markets?status=open](https://external-api.kalshi.com/trade-api/v2/markets?status=open) | 3 | passed |
| Metaculus | forecast_question | [https://www.metaculus.com/api/posts/?forecast_type=binary](https://www.metaculus.com/api/posts/?forecast_type=binary) | 3 | passed |
| PredictIt | prediction_contract | [https://www.predictit.org/api/marketdata/all/](https://www.predictit.org/api/marketdata/all/) | 3 | passed |
| Limitless | prediction_contract | [https://api.limitless.exchange/markets/active](https://api.limitless.exchange/markets/active) | 3 | passed |
| CoinGecko | asset_quote | [https://www.coingecko.com/en/coins/bitcoin](https://www.coingecko.com/en/coins/bitcoin) | 1 | passed |
| Coinbase | asset_quote | [https://api.coinbase.com/v2/prices/BTC-USD/spot](https://api.coinbase.com/v2/prices/BTC-USD/spot) | 1 | passed |
| Kraken | asset_quote | [https://api.kraken.com/0/public/Ticker?pair=XBTUSD](https://api.kraken.com/0/public/Ticker?pair=XBTUSD) | 1 | passed |
| Binance | asset_quote | [https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT](https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT) | 1 | passed |
| Bitstamp | asset_quote | [https://www.bitstamp.net/api/v2/ticker/btcusd/](https://www.bitstamp.net/api/v2/ticker/btcusd/) | 1 | passed |
| Deribit | asset_quote | [https://www.deribit.com/api/v2/public/ticker?instrument_name=BTC-PERPETUAL](https://www.deribit.com/api/v2/public/ticker?instrument_name=BTC-PERPETUAL) | 1 | passed |

## Query support

- Kalshi: open-contract catalogue or `/trade-api/v2/markets/<ticker>`. Optional `tickers` and `status` filters are rebuilt on the recommended `external-api.kalshi.com` host. The catalogue excludes multivariate event contracts. Prices remain the supplied dollar strings; no inferred probability is inserted.
- Metaculus: question URLs, `/api/posts/<post-id>/`, or the posts listing. The default listing uses `forecast_type=binary`; `numeric`, `date` and `multiple_choice` may be selected. Non-question announcements are excluded. Supplied aggregate data is retained, and hidden/unavailable forecasts remain null.
- PredictIt: public market URLs or the all-markets catalogue. The catalogue is fetched once, then bounded locally; returned contract lists also respect the limit and expose the upstream total.
- Limitless: active-market catalogue or `/markets/<slug>`. Outcome prices and volume remain source fields; “active” is not treated as a guarantee that trading is enabled.
- CoinGecko: coin pages or the `/api/v3/coins/markets` API URL, with `ids` and `vs_currency` filters. Public access worked in this run. An optional `SOCINT_COINGECKO_API_KEY` is sent only in the `x-cg-demo-api-key` header.
- Coinbase: public `/v2/prices/<BASE-QUOTE>/spot`. The returned currency pair must match.
- Kraken: public `/0/public/Ticker?pair=...`. The response must contain exactly one ticker. Upstream pair aliases are preserved.
- Binance: public `/api/v3/ticker/24hr?symbol=...` or `/en/trade/BASE_QUOTE`. Returned symbol identity is checked. Regional restrictions and rate limits remain errors.
- Bitstamp: public `/api/v2/ticker/<pair>/`.
- Deribit: public `/api/v2/public/ticker?instrument_name=...`. Returned instrument identity is checked. Some volume and open-interest fields have delayed publication, as described in the official documentation.

The provided examples are API query URLs where a website URL would be ambiguous. Unknown target paths, credentials embedded in URLs, wrong hosts, empty data, error envelopes and mismatched instruments fail explicitly. All requests are GET requests to fixed public market-data endpoints. No mirror fallback is used.

## Corrections observed during development

The first Metaculus catalogue query returned a platform announcement alongside forecasting questions. Adding the documented/observed forecast-type filter and rejecting entries without a `question` prevents announcements from becoming forecast records. Kalshi was changed from its still-supported shared host to its recommended external API host.

The first local capture harness called `seal_evidence(data)` without assigning its returned copy. This harness mistake produced seal failures after successful data extraction. Its summary is preserved in `family-markets/live-final`; the corrected harness and successful sealed captures are in `family-markets/live-final-v2`. These were separate executions; failure history was not overwritten.

## Verification

Twelve offline regression tests cover all ten normalizers, zero versus absent data, prediction/quote separation, Metaculus announcement filtering, collection/contract bounds, error and empty payloads, wrong instruments, unsafe targets, transport failure propagation, credential placement and upstream timestamps. Ruff and Python bytecode compilation pass for this module and its tests. The parent integration must additionally run the common CLI/live checker and CI.

```bash
python3 -m unittest discover -s tests -p test_platform_markets.py -v
python3 bin/socint --platform kalshi --url "https://external-api.kalshi.com/trade-api/v2/markets?status=open" --limit 3 --format json
python3 bin/socint --platform coinbase --url "https://api.coinbase.com/v2/prices/BTC-USD/spot" --format json
```

## Primary documentation

- [Kalshi](https://docs.kalshi.com/getting_started/quick_start_market_data)
- [Metaculus](https://www.metaculus.com/api/)
- [PredictIt](https://www.predictit.org/support/faq)
- [Limitless](https://academy.limitless.exchange/academies/api_academy/04_Markets.html)
- [CoinGecko](https://docs.coingecko.com/reference/coins-markets)
- [Coinbase](https://docs.cdp.coinbase.com/coinbase-app/track-apis/prices)
- [Kraken](https://docs.kraken.com/api-reference/market-data/get-ticker-information)
- [Binance](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)
- [Bitstamp](https://www.bitstamp.net/api/)
- [Deribit](https://docs.deribit.com/api-reference/market-data/public-ticker)

## Capture receipts

- kalshi: `2026-12-05T00:01:03.719580+00:00`; 3 records; root `a3d718ba7049beb5a3eca884bcfed014bedff9676f772c5e8fdeb2cb4917020b`.
- metaculus: `2026-12-05T00:01:04.143545+00:00`; 3 records; root `a82cf58da66da2bf8a834035bc9194e612c3781919573b153897f2a878581360`.
- predictit: `2026-12-05T00:01:05.066926+00:00`; 3 records; root `13db1429b4529d118cd839b9d793cab2ca740cb7de800dcefb81167c2b226302`.
- limitless: `2026-12-05T00:01:05.389828+00:00`; 3 records; root `7b22dea942b268806f7a052b335099f7864b224f73831569b18ce9499408b919`.
- coingecko: `2026-12-05T00:01:05.447135+00:00`; 1 records; root `c883418019fb68a18068747572bfdf881906bac3d4506aec1f82b35ecaa36465`.
- coinbase: `2026-12-05T00:01:05.512845+00:00`; 1 records; root `1f74a2f7828c7d8d1fe5a060dfbc026c6480324a8b4194162fe5dc32bf34639b`.
- kraken: `2026-12-05T00:01:05.577998+00:00`; 1 records; root `1154231d291dffd580aeed2ef9fd76de9ced3996bb2d6b98f69122f4c35f2fa9`.
- binance: `2026-12-05T00:01:06.636482+00:00`; 1 records; root `10a66852b478bb2587048bd65ae4b6c923866ccc4f9111270cea287da87c91eb`.
- bitstamp: `2026-12-05T00:01:06.932238+00:00`; 1 records; root `2ae58464fbafe025c624c9f1718e777ad5d3619fad096df549d7d9ae6a5f5d57`.
- deribit: `2026-12-05T00:01:06.981782+00:00`; 1 records; root `1d2657a1d9ef222f2ec24a43dc3c06fb39cf3711d449a451091803e05c2da19f`.
