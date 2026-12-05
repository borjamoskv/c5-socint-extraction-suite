# Additional platform catalog

The suite implements exactly **80 additional integrations**, ten per family, alongside the original 11 adapter selectors. A registry entry is backed by an extraction function; it is not merely a candidate URL. `socint --list-platforms` exports this catalog with access requirements.

Services share protocols where appropriate (RSS/Atom, MediaWiki and federation APIs). Each row is a named service or separately implemented software platform; different language editions or accounts are not counted as new platforms. Market quotes, video metadata, message directories and revision metadata are deliberately distinct capabilities.

| Family | Platforms | Count |
| --- | --- | --- |
| Social networks | TikTok, Flickr, DeviantArt, Pixelfed, Akkoma, Misskey, Friendica, LinkedIn, Pinterest, Threads | 10 |
| Forums and communities | Discourse, Lemmy, Stack Exchange, Lobsters, Slashdot, 4chan, NodeBB, Flarum, Tildes, LessWrong | 10 |
| Blogs and publishing | WordPress, Ghost, Medium, DEV Community, Blogger, LiveJournal, Dreamwidth, Write.as, Bear Blog, Tumblr | 10 |
| Video | Vimeo, Dailymotion, PeerTube, Odysee, Rumble, Bilibili, Coub, Streamable, Internet Archive, TED | 10 |
| Messaging | Discord, Slack, Matrix, Zulip, Rocket.Chat, Mattermost, Microsoft Teams, Google Chat, Webex, Twist | 10 |
| Code and package registries | GitLab, Bitbucket, Codeberg, Hugging Face, npm, PyPI, crates.io, RubyGems, Packagist, NuGet | 10 |
| Forecasting and market data | Kalshi, Metaculus, PredictIt, Limitless, CoinGecko, Coinbase, Kraken, Binance, Bitstamp, Deribit | 10 |
| Wikis and knowledge services | Wikidata, Fandom, Miraheze, wiki.gg, ArchWiki, Wikisource, UESP, OpenStreetMap Wiki, Wiktionary, Wikimedia Commons | 10 |

## Scope and access

| Selector | Capability | Access | Documentation |
| --- | --- | --- | --- |
| `tiktok` | Authorized own-video metadata through Display API. Player-only oEmbed is not evidence of video content. | token | [Source](https://developers.tiktok.com/doc/tiktok-api-v2-video-query/) |
| `flickr` | Public photo-feed titles, descriptions, authors and dates; not image downloads. | public | [Source](https://www.flickr.com/services/feeds/docs/photos_public/) |
| `deviantart` | oEmbed artwork metadata only; not full image content or comments. | public | [Source](https://deviantart.readme.io/docs/oembed) |
| `pixelfed` | Local public timeline or public status, using an origin-bound user token. | instance_token | [Source](https://developers.pixelfed.org/api/timelines) |
| `akkoma` | Local public timeline or public status through its Mastodon-compatible API. | public | [Source](https://docs.akkoma.dev/stable/backend/API/) |
| `misskey` | Public local notes or a specific note. Instance policy may disable public timelines. | public | [Source](https://misskey-hub.net/en/docs/for-developers/api/) |
| `friendica` | Local public timeline through the Mastodon-compatible API. | public | [Source](https://wiki.friendi.ca/docs/api-mastodon) |
| `linkedin` | Own authenticated member name and identifier through OIDC userinfo; no arbitrary profile scraping. | token | [Source](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2) |
| `pinterest` | Pins available to the authorized account. No private-board or secret-pin scope is requested. | token | [Source](https://developers.pinterest.com/docs/api/v5/pins-list/) |
| `threads` | Own app-scoped posts; not arbitrary public-profile discovery. | token | [Source](https://developers.facebook.com/documentation/threads/retrieve-and-discover-posts/retrieve-posts) |
| `discourse` | Public topic listings or the returned page of topic posts. | public | [Source](https://docs.discourse.org/) |
| `lemmy` | Public Lemmy v3 posts and supplied metrics, not all comments. | public | [Source](https://join-lemmy.org/api/) |
| `stackexchange` | Public questions and bodies; no answer or comment expansion. | public | [Source](https://api.stackexchange.com/docs/questions) |
| `lobsters` | Public story listings and descriptions; no comment expansion. | public | [Source](https://lobste.rs/about) |
| `slashdot` | Publisher-provided RSS 1.0 story descriptions, not comment bodies. | public | [Source](https://slashdot.org/faq/feeds.shtml) |
| `4chan` | Public board opening posts or bounded thread posts; no media download. | public | [Source](https://github.com/4chan/4chan-API) |
| `nodebb` | Public topic listings with attributed latest-reply excerpts, or bounded topic posts. | public | [Source](https://docs.nodebb.org/api/read/) |
| `flarum` | Public discussions with included first-post content and authors. | public | [Source](https://docs.flarum.org/rest-api/) |
| `tildes` | Public Atom topic entries; feed excerpts may omit content and comments. | public | [Source](https://tildes.net/topics.atom) |
| `lesswrong` | Public community posts from RSS; comments and full historical backfill are not fetched. | public | [Source](https://www.lesswrong.com/posts/dzF8vSdDtmWjCBBDr/secrets-of-the-lesswrong-rss-feed) |
| `vimeo` | Public video metadata only; no transcript or media download. | public | [Source](https://developer.vimeo.com/api/oembed/videos) |
| `dailymotion` | Public video metadata only; no transcript or media download. | public | [Source](https://developers.dailymotion.com/v0/reference/migration-guide-new-embed-endpoint) |
| `peertube` | Public video metadata only; no transcript or media download. | public | [Source](https://docs.joinpeertube.org/api-rest-reference.html) |
| `odysee` | Public video metadata only; no transcript or media download. | public | [Source](https://oembed.com/providers.json) |
| `rumble` | Public video metadata only; no transcript or media download. | public | [Source](https://oembed.com/providers.json) |
| `bilibili` | Observed public web metadata endpoint; not a documented stable developer API. No transcript. | public | [Source](https://api.bilibili.com/x/web-interface/view?bvid=BV1gk4y1w7vn) |
| `coub` | Public video metadata only; no transcript or media download. | public | [Source](https://oembed.com/providers.json) |
| `streamable` | Public video metadata only; no transcript or media download. | public | [Source](https://streamable-support.zendesk.com/hc/en-us/articles/35415672400916-API-Documentation) |
| `internetarchive` | Metadata of items classified as movies; no media download or transcript. | public | [Source](https://archive.org/developers/md-read.html) |
| `ted` | Public video metadata only; no transcript or media download. | public | [Source](https://oembed.com/providers.json) |
| `discord` | Public guild widget metadata; channel history requires an authorized bot and message-content permissions. | public | [Source](https://docs.discord.com/developers/resources/message#get-channel-messages) |
| `slack` | Authorized channel history; no private-workspace discovery. | token | [Source](https://docs.slack.dev/reference/methods/conversations.history/) |
| `matrix` | Public room directory metadata; readable room events require an authorized token. Encrypted events are not decrypted. | public | [Source](https://spec.matrix.org/latest/client-server-api/#get_matrixclientv3publicrooms) |
| `zulip` | Web-public message history without sign-in; explicit API history requires operator credentials. | public | [Source](https://zulip.com/api/get-messages) |
| `rocketchat` | Authorized channel history from the configured server. | instance_token | [Source](https://developer.rocket.chat/apidocs/get-channel-history) |
| `mattermost` | Authorized posts for a channel ID supplied by the operator. | instance_token | [Source](https://docs.mattermost.com/api) |
| `msteams` | Authorized channel messages for an operator-supplied team and channel; replies are not expanded. | token | [Source](https://learn.microsoft.com/en-us/graph/api/channel-list-messages?view=graph-rest-1.0) |
| `googlechat` | Authorized messages for an operator-supplied space. | token | [Source](https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/list) |
| `webex` | Authorized messages for an operator-supplied room. | token | [Source](https://developer.webex.com/messaging/docs/api/v1/messages/list-messages) |
| `twist` | Authorized comments for an operator-supplied thread. | token | [Source](https://developer.twist.com/v3/#get-all-comments) |
| `gitlab` | Public project commit metadata and messages; no source checkout. | public | [Source](https://docs.gitlab.com/api/commits/) |
| `bitbucket` | Public repository commit metadata and messages; no source checkout. | public | [Source](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/) |
| `codeberg` | Public repository commit metadata and messages; no source checkout. | public | [Source](https://codeberg.org/api/swagger) |
| `huggingface` | Public model, dataset or Space commit metadata and messages; main branch. | public | [Source](https://huggingface.co/docs/hub/api) |
| `npm` | Published package/version metadata; package code is not downloaded. | public | [Source](https://docs.npmjs.com/cli/commands/npm-view/) |
| `pypi` | Package release metadata with uploaded files; package code is not downloaded. | public | [Source](https://docs.pypi.org/api/json/) |
| `cratesio` | Crate version metadata including publisher, date and checksum; no code download. | public | [Source](https://crates.io/data-access) |
| `rubygems` | Gem version metadata and summaries; no code download. | public | [Source](https://guides.rubygems.org/rubygems-org-api/) |
| `packagist` | Composer package release metadata; expands minified fields; no code download. | public | [Source](https://packagist.org/apidoc) |
| `nuget` | Package registration/version metadata in the SemVer1-compatible registration view; no code download. | public | [Source](https://learn.microsoft.com/en-us/nuget/api/registration-base-url-resource) |
| `kalshi` | Public prediction contracts, prices and resolution rules; no orders or account data. | public | [Source](https://docs.kalshi.com/getting_started/quick_start_market_data) |
| `metaculus` | Public forecasting questions and supplied aggregates; unrevealed aggregates remain absent. | public | [Source](https://www.metaculus.com/api/) |
| `predictit` | Public prediction markets and contract quotes; bounded local subset of the public catalogue. | public | [Source](https://www.predictit.org/support/faq) |
| `limitless` | Public prediction market descriptions and supplied outcome prices; no wallet operations. | public | [Source](https://academy.limitless.exchange/academies/api_academy/04_Markets.html) |
| `coingecko` | Aggregated asset price/capitalization snapshots, not event probabilities. | public | [Source](https://docs.coingecko.com/reference/coins-markets) |
| `coinbase` | Public spot price for a supplied currency pair, not event probabilities. | public | [Source](https://docs.cdp.coinbase.com/coinbase-app/track-apis/prices) |
| `kraken` | Public asset-pair ticker snapshot, not event probabilities. | public | [Source](https://docs.kraken.com/api-reference/market-data/get-ticker-information) |
| `binance` | Public 24-hour asset ticker, subject to regional availability; not event probabilities. | public | [Source](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| `bitstamp` | Public asset-pair ticker, not event probabilities. | public | [Source](https://www.bitstamp.net/api/) |
| `deribit` | Public derivative ticker with upstream timestamps and delayed fields; not event probabilities. | public | [Source](https://docs.deribit.com/api-reference/market-data/public-ticker) |
| `wikidata` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `fandom` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `miraheze` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `wikigg` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `archwiki` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `wikisource` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `uesp` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `openstreetmap` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `wiktionary` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://www.mediawiki.org/wiki/API:Revisions) |
| `commons` | Public page revision IDs, edit summaries, supplied editor names and timestamps. No article body, media download, deleted revision or claim of editorial consensus. | public | [Source](https://commons.wikimedia.org/wiki/Commons:API) |
| `wordpress` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `ghost` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `medium` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `devto` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `blogger` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `livejournal` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `dreamwidth` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `writeas` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `bearblog` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |
| `tumblr` | Publisher-provided public RSS/Atom entries, possibly excerpts; no private posts, comments or historical backfill. | public | [Source](https://github.com/borjamoskv/c5-socint-extraction-suite/blob/codex/live-platform-adapters/docs/blog-platforms-2026-12-05.md) |

## Reproduce

```bash
socint --list-platforms
python3 scripts/check_live.py --live --targets tests/expansion_targets.json --output-dir live-80-new
python3 scripts/check_live.py --live --targets tests/expansion_targets.json --only forums,code --output-dir live-subset-new
```

A nonzero live-check exit is expected when a requested integration lacks credentials or a source fails. `metadata_only` and `directory_only` do not mean message bodies, captions or article text were extracted. The capture records `coverage` and `content_scope` where available. Fresh runs never overwrite earlier evidence.

To respect a provider interval, `--reuse NAME=JSON_FILE` accepts a recent, valid sealed capture. It preserves the original capture time, marks reuse explicitly and makes no network request for that target. This is not a new availability check.

Public and authenticated operations are documented per family: [forums](platform-forums.md), [code](platform-code.md), [video](platform-video.md), [wikis](platform-wikis.md), [markets](platform-markets.md), [social](platform-social.md), [messaging](platform-messaging.md), [blogs](blog-platforms-2026-12-05.md). Secrets belong in the process environment; do not put them in target URLs, reports or Git.
