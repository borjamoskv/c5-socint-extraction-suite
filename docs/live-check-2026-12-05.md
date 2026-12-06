# Live platform verification — 2026-12-05

Queries were executed from the local CLI on December 5, 2026 (Europe/Madrid). The recorded timestamps below use UTC. No cookies, paid endpoints or account sign-ins were used. This samples one operation per family; it does not certify every endpoint or ongoing availability.

**Result:** 10 of 11 adapter families returned real data. YouTube returned verified oEmbed metadata only. Reddit requires authorized credentials and was not live-verified after migration. Prediction markets were checked separately against both Polymarket and Manifold, producing 12 service rows.

| Service | Tested operation / target | Result | Observed items |
| --- | --- | --- | --- |
| x | [Public target](https://x.com/NASA) | PASS | Profile, item or metadata |
| substack | [Public target](https://www.oneusefulthing.org/) | PASS | posts: 3 |
| reddit | [Public target](https://www.reddit.com/r/Python/) | BLOCKED: credentials required | No capture |
| youtube | [Public target](https://www.youtube.com/watch?v=jNQXAC9IVRw) | LIMITED: metadata only | Profile, item or metadata |
| hackernews | [Public target](https://news.ycombinator.com/item?id=8863) | PASS | comments: 3 |
| bluesky | [Public target](https://bsky.app/profile/bsky.app) | PASS | Profile, item or metadata |
| telegram | [Public target](https://t.me/s/telegram) | PASS | messages: 3 |
| github | [Public target](https://github.com/python/cpython) | PASS | commits: 20 |
| wikipedia | [Public target](https://en.wikipedia.org/wiki/Python_(programming_language)) | PASS | revisions: 3, top_editors: 2 |
| mastodon | [Public target](https://mastodon.social/@Mastodon/117717532634152564) | PASS | Profile, item or metadata |
| polymarket | [Public target](https://polymarket.com/event/kraken-ipo-in-2025) | PASS | markets: 7 |
| manifold | [Public target](https://manifold.markets/ManifoldSports/gamerlegion-vs-froglings-dreamleagu) | PASS | Profile, item or metadata |

## Reproduced failures and corrections

- Telegram originally returned HTTP 200 with zero messages because an extra HTML attribute broke its regex. A message-scoped HTML parser now retains text, post IDs, dates and associated views, and selects the requested message rather than adjacent preview items.
- Wikipedia originally returned HTTP 429 with a browser User-Agent. The informative bot identity and encoded API parameters returned three actual revisions. API errors, missing pages and unavailable revisions are now errors, not fabricated evidence of consensus.
- YouTube originally stored 10,000 characters of a reader page (including an upstream 401 warning and navigation) as a transcript. It now fetches only actual oEmbed metadata, reports `metadata_only`, and leaves the transcript empty. Invalid metadata causes failure.
- X profiles succeeded on the old route during initial checks but later returned HTTP 404. The documented `/2/profile/{handle}` endpoint returned the expected profile and is now used by the adapter. The failure was retained in the local `live-final` run; the corrected run is `live-final-v2`.
- Reddit unauthenticated JSON failed and RSS returned 404/429. Official documentation confirms RSS retirement and OAuth requirements. The adapter now uses `oauth.reddit.com` with environment-supplied credentials and has no RSS/reader fallback. Neither required environment variable was supplied during this run. Mocked OAuth regression tests pass, but authenticated real-service behavior remains unverified.
- Hacker News ignored the requested depth/count and discarded comment IDs/timestamps. The same item now returns at most three comments at depth one, with IDs and timestamps for temporal analysis.
- HTTP 429 now stops retries and reports `Retry-After` when supplied. Authenticated requests cannot follow a cross-origin redirect with their Authorization header.

## Verification and limits

- 40 discovered offline tests pass, including the 40-check legacy suite and regressions based on observed failures; Ruff and bytecode compilation pass.
- Python 3.9 and 3.13 were checked locally; pytest in the clean test environment reports 40 tests and 13 subtests passed.
- Every successful live JSON document passed its v2 Merkle verification. Integrity is relative to the stored root, not proof of source truth.
- The live checker intentionally exits 1 because Reddit is blocked. Limited YouTube metadata is explicitly labelled and is not reported as caption extraction.
- `--limit` remains adapter-specific: for example, the GitHub Atom adapter returned 20 commits. The checker records actual counts.
- No authenticated Reddit capture, live caption download, exhaustive endpoint testing, or new-platform validation is claimed.

## Reproduce

```bash
python3 scripts/check_live.py --live --targets tests/live_targets.json --output-dir live-check-new
python3 -m unittest discover -s tests -v
ruff check . -q
```

Use a new output directory for each run. The tool preserves prior runs and fails explicitly for credentials, transport, empty content or invalid seals. Targets may change or disappear.

## Sources

- [FxEmbed profile API v2](https://docs.fxembed.com/api/twitter/operations/2profilehandle/)
- [Wikimedia User-Agent policy](https://foundation.wikimedia.org/wiki/Policy:User-Agent_policy)
- [YouTube captions authorization](https://developers.google.com/youtube/data/guides/implementation/captions)
- [Reddit RSS retirement notice](https://support.reddithelp.com/hc/en-us/articles/55472297340308-Changelog-November-10-2026)
- [Reddit Data API requirements](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)

## Capture receipts

- x: `2026-12-04T23:28:22.239014+00:00`; status `passed`; root `eb3d4519fb7e1f1d6b5b58d3220682cf5daba5ae025b8b7875e9e49c24a3f58c`.
- substack: `2026-12-04T23:28:23.314842+00:00`; status `passed`; root `1c427c74704ac3ae9d0225b3e084a246e4ec3c14ea609168ef2c4b6e5d701247`.
- reddit: `2026-12-04T23:28:25.714726+00:00`; status `credentials_required`; root `not available`.
- youtube: `2026-12-04T23:28:25.792274+00:00`; status `metadata_only`; root `ab5a11ff264c16437b7fff64b25e2d18ef95098d65c22851cf3045efb6a198cd`.
- hackernews: `2026-12-04T23:28:26.053304+00:00`; status `passed`; root `92d96c64dd6c87e5392a7f25776a713e934aee3f6eb79fd4e44817447433fd43`.
- bluesky: `2026-12-04T23:28:26.756772+00:00`; status `passed`; root `3f744a1fcf8e7393e12dd7e558a475dbeab9ffc90ecd5f5f1863e003b7f523a0`.
- telegram: `2026-12-04T23:28:27.490486+00:00`; status `passed`; root `4c328d323927e38c0c668fbc2105e5eebef2b30a5f186997789832f9e4f65e61`.
- github: `2026-12-04T23:28:28.486329+00:00`; status `passed`; root `c0670fe5a7f524bd592ec785834668255845c463c79825ae2e951f4aed945def`.
- wikipedia: `2026-12-04T23:28:30.594899+00:00`; status `passed`; root `5c4b76a627981ab753bd4a50ac15d6c0a6f3492f6c2683d3535fb663fb3454d0`.
- mastodon: `2026-12-04T23:28:31.493692+00:00`; status `passed`; root `9a0b9fb4ebe4ff4be37ebde065b5ae8b9d553b7d2121ba1f50fe9d971d5554c5`.
- polymarket: `2026-12-04T23:28:31.858571+00:00`; status `passed`; root `e4d435d3986c46ce25b3e289ff5bc2c24f771a5f6f710b8c2be2afe5a5df5617`.
- manifold: `2026-12-04T23:28:32.122751+00:00`; status `passed`; root `6d7a16d003080a2bb99cc5037f1dc660ccfab4e6924466baf7deee9d821a7996`.
