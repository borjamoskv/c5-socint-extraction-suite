# c5-socint-extraction-suite

A Python toolkit for collecting bounded records from public sources and
authorized APIs, analyzing interaction patterns, and preserving locally
verifiable evidence in JSON or SQLite.

**Version 1.7.0 · Python 3.9+ · No third-party runtime dependencies · MIT license**

By Borja Fernández Angulo, researcher in complex systems.

## Platform coverage

Version 1.7.0 includes **11 core adapter families** and **80 additional
integrations** across social networks, forums, blogs, video, messaging, code,
markets, and wikis. See the [integration catalog](docs/platform-catalog.md) for
each provider's access requirements and capture scope.

The live report dated 5 December 2026 records **71 verified captures across 80
additional integrations**, measured on selected targets.

| Live result | Integrations |
| --- | ---: |
| Data records (`passed`) | 58 |
| Metadata only | 12 |
| Directory only | 1 |
| Authorized live validation pending | 9 |

The [live validation matrix](docs/expansion-live-2026-12-05.md) lists the targets,
observed scopes, and pending integrations. Core adapter results are recorded in
the [separate live report](docs/live-check-2026-12-05.md).

## Install and run

```bash
git clone https://github.com/borjamoskv/c5-socint-extraction-suite.git
cd c5-socint-extraction-suite
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
socint --help
```

Without installation, run `python3 bin/socint --help` from the checkout. Both
entry points use the same `src/socint/core.py` implementation.

## Collect, seal, and verify

```bash
socint --url 'https://news.ycombinator.com/item?id=40000000' \
  --format json --network --cib-matrix --save-vault \
  --vault-db ./evidence.db --output evidence.json

# Offline integrity verification; returns nonzero if verification fails.
socint --verify evidence.json
```

Every successful extraction receives a `sha256-json-v2` Merkle seal **after**
analysis, graph construction, and capture-ID assignment. Verification covers
field names, JSON values and types, nested content, and seal metadata. Object
key order does not affect verification; array order does.

The seal detects changes relative to its recorded hash. It is not a digital
signature, trusted timestamp, source authentication, fact check, or guarantee
of legal admissibility. Someone who can change the evidence and recompute the
seal can replace both. Keep a trusted external copy of the root when needed.

### Compatibility with earlier captures

Version 1.5 uses a new hash format. Earlier unversioned seals hashed values
without binding field names or scalar types and cannot be verified as v2.
`--verify` rejects legacy or missing seals; it never silently upgrades them.
Preserve originals when explicitly resealing old material. Resealing only
establishes integrity of the supplied current content.

## Batch processing and automation

Put one URL per line in `urls.txt`. Blank lines and lines whose first non-space
character is `#` are ignored.

```bash
socint --batch urls.txt --format json --output captures.json
socint --verify captures.json
socint --batch urls.txt --format csv --output dataset.csv
```

- `--url --format json` emits one JSON object.
- `--batch --format json` emits an array, including for a one-target batch.
- Status and error messages go to stderr; stdout remains usable as data.
- A failed target does not stop the remaining targets. Successful results are
  emitted, and the process returns **1** if any target failed.
- Exit **0** means success; exit **2** indicates invalid CLI usage.
- If every target fails, an existing output file is left untouched.
- Completed output files are replaced atomically. Multiple output files and
  SQLite writes are not one shared transaction; a saved capture may remain if
  a later export fails.
- Multi-target batches reject HTML and graph/STIX sidecar exports before
  fetching, avoiding overwritten graphs and concatenated HTML documents.

Use one primary mode at a time: `--url`, `--batch`, `--pivot`, `--verify`,
`--vault-stats`, or `--vault-query`.

## Local evidence vault

`--save-vault` stores the complete emitted document, including analyses and the
final seal, in `socint_vault.evidence_json`. Each capture has its own UUID;
repeated captures and matching platform source IDs no longer replace earlier
rows. An explicitly reused `vault_record_id` fails instead of overwriting data.

Existing databases receive an additive `evidence_json` column on their next
write. Existing rows remain unchanged with `NULL` in that column: missing
historical evidence cannot be reconstructed by migration. Read-only operations
do not initialize or migrate databases.

```bash
socint --vault-stats --vault-db ./evidence.db
socint --vault-query \
  'SELECT record_id, platform, author, captured_at FROM socint_vault;' \
  --vault-db ./evidence.db
```

The default database path remains `~/.gemini/antigravity/socint_vault.db`.
Use `--vault-db` to select another path. The Python `save_to_vault` API can also
store unsealed documents; it rejects a present but invalid or legacy seal.
The vault is ordinary SQLite storage, not encrypted or protected against a
local process with write access.

## Platform adapters

| Platform | Public data path |
| --- | --- |
| X / Twitter | FxTwitter and syndication endpoints; posts, profiles, thread unfolding |
| Substack | Public archive/post endpoints, HTML, comments, recommendations |
| Reddit | OAuth Data API; requires operator credentials; no RSS fallback |
| YouTube | Public oEmbed video metadata; does not retrieve captions |
| Hacker News | Algolia items and Firebase user profiles |
| Bluesky | Public ATProto AppView posts and profiles |
| Telegram | Public channel/message web previews |
| GitHub | Public user activity and repository Atom feeds |
| Mastodon | Public status API on a selected instance |
| Prediction markets | Polymarket and Manifold public endpoints |
| Wikipedia | MediaWiki revision history |

These are implemented adapters, not an uptime guarantee. Remote APIs, access
restrictions, rate limits, deleted content, and HTML changes can affect results.
Extraction sends requests to the selected services and, for some adapters,
third-party mirrors. Local report generation does not make collection offline.

## Analysis and exports

The toolkit includes rule-based epistemic classification, lexical similarity,
author concentration, temporal burst statistics, lexical diversity, sentiment
lexicons, interaction graphs, PageRank, and co-occurrence analysis. These are
exploratory indicators. Scores do not establish that an account is a bot, that
text is AI-generated, that a claim is true, or that users are coordinating.
No real-world false-positive rate is established by the bundled fixtures.

```bash
# Generate candidate profile URLs without claiming they share an identity.
socint --pivot example --format json

# Graph exports and centrality for one target.
socint --url 'https://news.ycombinator.com/item?id=40000000' \
  --network --centrality-check --export-mermaid graph.mmd \
  --export-dot graph.dot --export-gexf graph.gexf

# Standalone report (no CDN required to view it).
socint --url 'https://news.ycombinator.com/item?id=40000000' \
  --format html --output report.html
```

Markdown and CSV reports are also available. `--export-stix bundle.json`
produces a STIX-shaped export; interoperability with every STIX 2.1 consumer
has not been certified. Sidecar exports are derived views; `--verify` accepts
the sealed JSON document or JSON batch, not HTML, CSV, graph, or STIX files.

For compatibility, `--burst-check`, `--lexical-check`, `--sentiment-check`, and
`--merkle-seal` remain accepted. The corresponding analyses run automatically
when input data is available, and extraction sealing is always enabled.
`--limit` and `--depth` are adapter-specific, not global collection guarantees.
Hacker News now bounds comment traversal and retains timestamps; Telegram and
Wikipedia honor the collection limit.

## 80 additional platforms

The installed catalog lists the additional integrations and their requirements.

```bash
socint --list-platforms
socint --url 'https://medium.com/@medium' --limit 3 --format json
socint --platform gitlab --url 'https://gitlab.com/gitlab-org/gitlab' --limit 3
socint --platform wordpress --url 'https://wordpress.org/news/' --save-vault
python3 scripts/check_live.py --live --targets tests/expansion_targets.json \
  --output-dir live-80-new
```

Known managed hosts are detected automatically; select `--platform` for
self-hosted services or custom domains. Target formats and environment variables
are listed in the family documentation. Authenticated requests are restricted
to the configured provider origin. Credentials embedded in URLs or invalid
headers are rejected without being printed.

Coverage is explicit: feeds can contain excerpts, video services expose metadata,
wiki services expose revision records, and code registries expose package metadata.
Discord public widgets and Matrix public directories do not expose message history.
Six market services expose asset quotes, not prediction probabilities. A missing
credential or empty/error response is never a successful extraction.

JSON and the vault preserve complete normalized captures. Markdown includes
structured records; CSV appends scope fields and `records_json` for new
integrations. Live checks run separately from offline CI and preserve failed
attempts. See [the dated expansion report](docs/expansion-live-2026-12-05.md).

## Development and verification

```bash
make check                 # stdlib unittest discovery plus bytecode compilation
python3 -m pip install ruff==0.15.6
make lint
# Optional, if pytest is installed:
pytest -q
```

The test suite includes the 40 legacy checks and regression cases for hash
collisions, tampering, malformed verification files, batch output, process exit
codes, capture retention, additive migration, and complete-document storage.
All tests use synthetic fixtures and temporary databases. CI runs discovery,
compilation, lint, and installation on Ubuntu 24.04 and macOS 15 Intel with Python 3.9–3.13.
The expansion commit `8a44292` passed all 10 offline matrix jobs in the
[PR #2 CI run](https://github.com/borjamoskv/c5-socint-extraction-suite/actions/runs/47468888353).
Live availability is tracked separately in the dated reports above.

See [the seal format](docs/evidence-format.md), [LICENSE](LICENSE), and
[SECURITY.md](SECURITY.md).

## Live service checks

The optional checker exercises all 11 adapter families (12 services because
prediction markets include Polymarket and Manifold). It checks returned content
and the final seal rather than treating HTTP 200 or an empty document as success.
It is separate from offline CI and writes fresh captures to a new directory:

```bash
python3 scripts/check_live.py --live --targets tests/live_targets.json \
  --output-dir live-check-2026-12-05
```

The example targets are public snapshots and may disappear or change. Results
are observations from one execution, not a platform uptime guarantee. YouTube
is reported as `metadata_only`; no web page or navigation text is presented as
a transcript. See [the dated live-check report](docs/live-check-2026-12-05.md).

Reddit's [official API guidance](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
requires OAuth. Configure `REDDIT_ACCESS_TOKEN` and `REDDIT_USER_AGENT` in the
process environment using your own authorized app. The latter should identify
your app/version and Reddit contact as specified by Reddit. Credentials are
never printed or stored in reports. Without them, the adapter returns a clear
error before making a request. Native RSS was [retired on November 13, 2026](https://support.reddithelp.com/hc/en-us/articles/55472297340308-Changelog-November-10-2026);
the adapter no longer retries RSS or routes API failures through a mirror.

The default HTTP User-Agent identifies this project; `SOCINT_USER_AGENT` can
supply an operator-specific contact. Wikimedia requires an [informative client
identity](https://foundation.wikimedia.org/wiki/Policy:User-Agent_policy), not a
browser impersonation. HTTP 429 stops retries and reports `Retry-After` when
provided. A rate limit is not converted into a successful extraction.
