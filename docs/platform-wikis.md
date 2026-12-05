# Wiki and knowledge service integrations

Ten additional services expose public page revision metadata through the MediaWiki Action API. They share an engine; this is a count of knowledge services, not ten different software engines or operators. Wikidata, Wiktionary, Wikisource and Wikimedia Commons are distinct Wikimedia projects. A hosting network or language edition is never counted again as another integration.

## Coverage

Each adapter returns page and revision identifiers, a revision-specific source link, the actual edit summary, supplied editor name, timestamp, parent revision and byte size. Missing values remain null. Hidden editor names and comments remain hidden even if malformed upstream data supplies them. The output declares `content_scope: revision_metadata`. It does not contain article bodies, structured Wikidata claims, dictionary definitions or downloaded Commons media, and it makes no claim of editorial consensus.

A public article URL or `index.php?title=Article` is required. Revision-specific URLs are rejected explicitly instead of silently querying the latest revision. Limits are enforced locally and capped at the API maximum of 500 revisions. API errors, unavailable pages, empty revision lists, malformed records and transport failures fail without retrying another service. The production HTTP helper supplies the project User-Agent and handles HTTP 429.

## Real-service verification: 2026-12-05

The production adapter functions and HTTP helper were executed directly with a limit of three records. This is a bounded operation sample, not exhaustive endpoint certification. All ten services returned three actual revisions, for 30 records total; every resulting v2 seal verified. Capture timestamps below use UTC.

| Selector | Service | Target | Result | Records |
| --- | --- | --- | --- | --- |
| `wikidata` | Wikidata | [Q42](https://www.wikidata.org/wiki/Q42) | passed | 3 |
| `fandom` | Fandom | [Anakin Skywalker](https://starwars.fandom.com/wiki/Darth_Vader) | passed | 3 |
| `miraheze` | Miraheze | [Miraheze Meta](https://meta.miraheze.org/wiki/Miraheze) | passed | 3 |
| `wikigg` | wiki.gg | [Terraria](https://terraria.wiki.gg/wiki/Terraria) | passed | 3 |
| `archwiki` | ArchWiki | [Arch Linux](https://wiki.archlinux.org/title/Arch_Linux) | passed | 3 |
| `wikisource` | Wikisource | [The Time Machine](https://en.wikisource.org/wiki/The_Time_Machine) | passed | 3 |
| `uesp` | UESP | [Skyrim:Skyrim](https://en.uesp.net/wiki/Skyrim:Skyrim) | passed | 3 |
| `openstreetmap` | OpenStreetMap Wiki | [Map features](https://wiki.openstreetmap.org/wiki/Map_features) | passed | 3 |
| `wiktionary` | Wiktionary | [dictionary](https://en.wiktionary.org/wiki/dictionary) | passed | 3 |
| `commons` | Wikimedia Commons | [Commons:Welcome](https://commons.wikimedia.org/wiki/Commons:Welcome) | passed | 3 |

## Initial failures retained

- The initial Gentoo target `Gentoo_Linux` did not exist. The actual `Gentoo` page first returned three revisions at 2026-12-04 23:58 UTC, but subsequent global CLI checks failed with a read timeout and HTTP 502. These are service failures, not malformed revision data. Gentoo was removed from the current catalog and replaced by Wikisource after a successful real query. All earlier successes and failures remain in their original capture directories; no further Gentoo retries were made.
- Bulbapedia returned HTTP 403. It was excluded, with no alternate host or reader proxy used.
- Liquipedia returned HTTP 406 requiring gzip. Its published MediaWiki API terms also exclude the non-editing data use required here, so no adapter or workaround was added.
- A DokuWiki public raw-export candidate returned HTTP 402 and was excluded.
- Wiktionary and Wikimedia Commons were tested as separate knowledge services and added in place of unavailable candidates.

The local `family-wikis` scratch directory preserves `probe-before.json`, `probe-corrections.json`, `probe-commons.json` and the final captures. It is not part of the repository. The global `expansion-cli-live-1` and `expansion-gentoo-retry` directories preserve the Gentoo failures, while `family-wikis/live-wikisource` contains the separate replacement capture. No failure is reclassified as a successful retry.

## Usage and regression checks

```bash
python3 bin/socint --platform wikidata --url https://www.wikidata.org/wiki/Q42 --limit 3 --format json
python3 bin/socint --platform archwiki --url https://wiki.archlinux.org/title/Arch_Linux --limit 3 --format json
python3 -m unittest discover -s tests -p test_platform_wikis.py -v
```

Nine offline tests cover the ten service routes, identifiers and timestamps, redirects to canonical titles, absent/hidden fields, unsupported URLs, query encoding, limits, duplicate revisions, API errors and failure propagation. Ruff and bytecode compilation pass for this module and its tests.

## Primary references

- [MediaWiki revision API](https://www.mediawiki.org/wiki/API:Revisions)
- [Wikimedia Commons API](https://commons.wikimedia.org/wiki/Commons:API)
- [Wikimedia client identification](https://foundation.wikimedia.org/wiki/Policy:User-Agent_policy)
- [Liquipedia API terms](https://liquipedia.net/api-terms-of-use)

## Capture receipts

- `wikidata`: `2026-12-04T23:58:47.947522+00:00`; page `138`; root `869dbfbed76d85a8c7d8077b5e414d4960ed87db27b98a98c64c6659e4d41619`.
- `fandom`: `2026-12-04T23:58:47.947888+00:00`; page `452390`; root `0be1a1e6a14d1557cc44287cb0b92e62f18c9883d499d5a0c1baeb56e8b40489`.
- `miraheze`: `2026-12-04T23:58:47.948011+00:00`; page `28`; root `64427ac1f94de9aa3af5b0396ab1dc510ab0e2ae06c44b735b72071c99402d03`.
- `wikigg`: `2026-12-04T23:58:48.281869+00:00`; page `13451`; root `7eceb9560691f966585bdb7c22a8ae70c81f91bbbd608f093bc71aa88abd1044`.
- `archwiki`: `2026-12-04T23:58:48.479120+00:00`; page `2072`; root `1209548e854df618c15f5bfdd11acb7216170ef1fc6bcdc00b5f3c7449c4d1f7`.
- `uesp`: `2026-12-04T23:58:48.875878+00:00`; page `97803`; root `adc7028e5786fa1cbb9ced562b18d8a3329e63f33ef6ee38a0ee4e0be4def210`.
- `openstreetmap`: `2026-12-04T23:58:48.876287+00:00`; page `1156`; root `c24a78e0ccf9b189e32a08768ee80f0b386a9236cae086da3966ceebf06a3342`.
- `wiktionary`: `2026-12-04T23:58:49.084273+00:00`; page `16`; root `8386a1af163a8bb77c06380b1be24da55e08703c22db2a899b2d3731cbdca915`.
- `commons`: `2026-12-04T23:58:49.181610+00:00`; page `591080`; root `ec89eb9bbba8a5ea777ff04103f451c090d9697c471c2fea9dc54b92574a2d06`.
- `wikisource`: `2026-12-05T00:14:54.832476+00:00`; page `733473`; root `61b5e51f9d1c97ee5246841e929fb964f83e733bf28931356c7030f165db8d8f`.
