# Eight-family expansion: live evidence, 2026-12-05

The catalog contains exactly **80 additional integrations: ten in each of eight families**. The original 11 adapter selectors remain separate.

**71/80 integrations returned validated source data**: 58 `passed`, 12 `metadata_only`, and one `directory_only`. Nine still require usable credentials and authorized targets. This is not an 80/80 authenticated or full-content pass.

These are bounded observations, normally up to three records. The consolidated matrix verifies original saved captures; consolidation does not issue new network requests. Every successful capture has a valid v2 Merkle seal and passes the current provider content contract. Original failures are retained.

## Coverage by family

| Family | Implemented | Data returned | Remaining access gaps |
| --- | ---: | ---: | --- |
| social | 10 | 5 | tiktok, pixelfed, linkedin, pinterest, threads |
| forums | 10 | 10 | None on the selected public targets |
| blogs | 10 | 10 | None on the selected public targets |
| video | 10 | 10 | None on the selected public targets |
| messaging | 10 | 6 | rocketchat, mattermost, msteams, googlechat |
| code | 10 | 10 | None on the selected public targets |
| markets | 10 | 10 | None on the selected public targets |
| wikis | 10 | 10 | None on the selected public targets |

## What was actually exercised

- Social: public notes/photo feeds and artwork metadata. TikTok requires an owned video through Display API; LinkedIn covers the authorized profile, not arbitrary people.
- Forums and blogs: bounded public post/feed records; excerpts and pagination limits remain explicit.
- Video: all ten integrations return metadata only, without captions or media downloads.
- Messaging: Discord widget channel metadata, Matrix public room directory, Zulip public messages, and authenticated controlled messages from Twist, Webex and Slack. Twist and Webex used one-member spaces; Slack used a dedicated channel whose sole member was the test bot. Test content is synthetic, while the API calls and persistence are real.
- Code: commit/project metadata or package versions, depending on the service.
- Markets: four forecast services and six asset-price feeds. Asset prices are not probabilities.
- Wikis: revision metadata, editor names where supplied and edit summaries; not article bodies.

## Corrections and retained failures

1. Misskey renotes initially lost nested source content. The shared validator rejected a contentless record in the full CLI run. The adapter now preserves nested renotes and attachment links, skips unreadable notes, and passed a subsequent fresh live query. The original failure and separately labelled stored-response replay remain available locally.
2. Gentoo Wiki passed an early family probe but later timed out twice and returned a gateway failure. It was removed from the final ten and replaced by Wikisource, which returned three real revisions. This replacement does not turn the Gentoo attempts into successes.
3. TikTok public oEmbed returned only a player configuration; it is not counted as evidence of actual video metadata. The authenticated Display API is used instead.
4. Pinterest Pin responses must match the requested ID. Flickr photo/album URLs cannot silently fall back to an account feed. Discord message permalinks fetch and verify that exact message.
5. Authenticated transport rejects cross-origin redirects, malformed credential headers, and credentials embedded in URL queries/fragments. Diagnostics redact configured secrets. Responses are size-bounded; HTTP 429 remains an error.
6. Markdown and CSV retain structured records, prices, source fields and coverage. Actor graphs use source authors rather than inventing one author for aggregate text.
7. The first authenticated Twist query selected an onboarding thread with no comments and correctly failed. A subsequent controlled one-member thread returned the exact control comment through the real API.

## Account setup follow-up

An operator-authorized receiving alias was created and external confirmation mail was delivered. Test accounts are available for Twist, Webex and Slack. Passwords and test API tokens are stored encrypted outside the repository; no credentials are included in captures or this report.

Twist supplied a working personal test token with full scopes; only the adapter read was used for extraction. The separate setup created the controlled thread/comment. [Twist announces retirement on March 1, 2027](https://twist.com/help/articles/move-your-team-from-twist-to-todoist-comms-cAhB9a6GO); this adapter does not claim Todoist Comms compatibility.

The earlier Slack CAPTCHA and isolated Webex clipboard failures remain part of the setup history. Slack later reached email verification after human intervention; its internal app was installed and the production adapter matched the exact control message. Mac Maestro completed the Webex token transfer and native browser control assisted Slack controls that did not retain Mac Maestro selections. Webex supplied a 12-hour personal developer token, verified against the test account before creating a one-member room. Both fresh captures verify their Merkle seals. No adapter change was needed for these two successful reads.

Pixelfed.social publishes a rule excluding AI agents, so an account was not created there. Other pending integrations still need provider-authorized API credentials and target resources; mailbox creation alone is not API authorization. A local Rocket.Chat installation was not started: no container runtime was running and the host had only 1.9 GiB available. No existing files were deleted to make space. A one-hour hosted Mattermost preview was provisioned with the provider's preloaded demo profile and data; this browser session is not counted as an authenticated adapter test.

## Offline and package verification

- `python3 -m unittest discover -s tests -v`: 186 tests, including the legacy suite.
- `pytest -q`: 186 tests and 308 subtests passed.
- Ruff, bytecode compilation and whitespace checks passed.
- Version 1.7.0 wheel built and installed; installed `socint --list-platforms` returns 80 entries.
- Offline CI is separate from network checks and cannot establish authenticated service availability. PR CI results are recorded on the pull request for its exact commit.

## Consolidated receipts

`Observed UTC` is the original CLI start time. Older captures without `captured_at` retain their original local `sealed_at` timestamp; timestamps are not restamped. Slashdot reuses its sealed family capture to respect its request interval; the source capture time remains unchanged. Merkle verification checks saved content integrity, not a third-party timestamp or source truth.

| Platform | Result | Records | Observed UTC | Merkle root |
| --- | --- | ---: | --- | --- |
| `tiktok` | `credentials_required` | — | `2026-12-05T00:07:49.641855+00:00` | `no capture` |
| `flickr` | `passed` | 3 | `2026-12-05T00:07:49.731435+00:00` | `106ab31e0c107f847f5b151f14213fed328be8ae1dd0b85dca2918b26a9790de` |
| `deviantart` | `metadata_only` | 1 | `2026-12-05T00:07:50.645215+00:00` | `3a7e0bdf57f0eeebffed235b1107f978e4453f79fc6036a4fed5ca15951bacd5` |
| `pixelfed` | `credentials_required` | — | `2026-12-05T00:07:51.363326+00:00` | `no capture` |
| `akkoma` | `passed` | 3 | `2026-12-05T00:07:51.457067+00:00` | `2c3fbd6dc60edaab6e421df49190d522d1f8f23a2c1246de7b4b6c084eb7601c` |
| `misskey` | `passed` | 3 | `2026-12-05T00:19:36.015742+00:00` | `cfbc6bd471b9efae6cdd250a0873b143103960b40f6454f4f41bcc4ec573246d` |
| `friendica` | `passed` | 3 | `2026-12-05T00:07:53.169981+00:00` | `77c2477e5dbd64d136c9f0fb4c38e0f63fbdeb1f1d96a9f896615c6e5d50608b` |
| `linkedin` | `credentials_required` | — | `2026-12-05T00:07:53.813974+00:00` | `no capture` |
| `pinterest` | `credentials_required` | — | `2026-12-05T00:07:53.899145+00:00` | `no capture` |
| `threads` | `credentials_required` | — | `2026-12-05T00:07:53.981690+00:00` | `no capture` |
| `discourse` | `passed` | 3 | `2026-12-05T00:07:54.064192+00:00` | `1b60689ee203ad1a97de79ac260dcfc8484abd2bff8acb0caeef39d163c3b612` |
| `lemmy` | `passed` | 3 | `2026-12-05T00:07:54.903776+00:00` | `ab6b4e0fa27b37c4ab8684117b24f613c51409542b1bc24ee79a27133b385ff3` |
| `stackexchange` | `passed` | 3 | `2026-12-05T00:07:55.176583+00:00` | `064a67483203c7430080a0cefc65823ddd1076ae746c307b2e6898df6168b7aa` |
| `lobsters` | `passed` | 3 | `2026-12-05T00:07:55.568655+00:00` | `72e507d1dabaf9db8eda19e0328abcb4ce73ea88caea628c9a26f4fbd8ff31a2` |
| `slashdot` | `passed` | 3 | `2026-12-04T23:54:29.399867+00:00` | `5ae933385194ef7a596cae0f707ae6995178ebe36ec921435f498b0f9a55f147` |
| `4chan` | `passed` | 3 | `2026-12-05T00:07:56.384808+00:00` | `03621a3d2132e6bf3823c327d0b91aa2ccfd03d08d21c3abce2f258bf5267e42` |
| `nodebb` | `passed` | 3 | `2026-12-05T00:07:56.791707+00:00` | `c3b5d60a77d4ff4eadf0289d74aadc27d70318dc5f3b4b77073f70aebd3aad12` |
| `flarum` | `passed` | 3 | `2026-12-05T00:07:57.568602+00:00` | `85a57cbd1597a1e862b3f03d3a3775001aa899b07fc0d73783b567d0442e62be` |
| `tildes` | `passed` | 3 | `2026-12-05T00:07:58.175464+00:00` | `4acd5c4447a5119c0f7e4828f6306afad2050847872a2df037217649ac1a37da` |
| `lesswrong` | `passed` | 3 | `2026-12-05T00:07:59.074876+00:00` | `08f51c39d0cf7825c7bd1eefe096691333d1d37d270190986e370d7d01f2906c` |
| `vimeo` | `metadata_only` | 1 | `2026-12-05T00:07:59.439724+00:00` | `5c341c022bdfa4655a15cd645f1857d6b9bc013c6da89595c509dfe49f06c0e5` |
| `dailymotion` | `metadata_only` | 1 | `2026-12-05T00:07:59.784400+00:00` | `0556c8cb816c5d8e523dcce7e2ca68cb1d9dbfb9e30aa7e2b1247530484aac2b` |
| `peertube` | `metadata_only` | 1 | `2026-12-05T00:08:00.040330+00:00` | `c5aea6e0d0f4bb2e7c8f9566d0dd9a9384e964aa22d2e5ad4c65ad3005876986` |
| `odysee` | `metadata_only` | 1 | `2026-12-05T00:08:00.469266+00:00` | `47d21b25e36242cf676c9b54ea6eede468b38aa9860e547d62710caa3b692a38` |
| `rumble` | `metadata_only` | 1 | `2026-12-05T00:08:01.087649+00:00` | `8e1392e97cf9c492ea43a4ea4585d96a6a7e9dd4bac43430e90dc383cad02380` |
| `bilibili` | `metadata_only` | 1 | `2026-12-05T00:08:01.769993+00:00` | `fe3d5afadd7a45e5ea89c358c3e7c421d21f51edf9fb04a95674b2fce6451abc` |
| `coub` | `metadata_only` | 1 | `2026-12-05T00:08:02.276162+00:00` | `3a2633d3f9841b486155c685b65c2ec916238c298f919bda7ae3799877faedc7` |
| `streamable` | `metadata_only` | 1 | `2026-12-05T00:08:02.620083+00:00` | `79c11be50de6e1464313477cf618c78febef48a7857a8236280a772ef6220672` |
| `internetarchive` | `metadata_only` | 1 | `2026-12-05T00:08:03.199137+00:00` | `cb3a069f1147cf66362ce8189c6c45cbd5c447ec258e603bcf36ba28030b10a5` |
| `ted` | `metadata_only` | 1 | `2026-12-05T00:08:04.362211+00:00` | `324872e61e445c86e3789f8cdc0eb738a3a7a1522b12ea70542381f7c9f130cf` |
| `discord` | `metadata_only` | 3 | `2026-12-05T00:08:04.579721+00:00` | `28912e2d4e04a24f858fc986858ac09fbf30ee8c1d05c1002272d36d3b09702d` |
| `slack` | `passed` | 2 | `2026-12-05T02:31:35.640955+00:00` | `f767cc3c4dcb26812de6f696b51875b264ba0a5bd539afe58ad69b11b163f726` |
| `matrix` | `directory_only` | 3 | `2026-12-05T00:08:05.266726+00:00` | `66a63ad291be625f598d4f7c48ccf784974643dbff213a1ac025d1c94afc0708` |
| `zulip` | `passed` | 3 | `2026-12-05T00:08:05.563001+00:00` | `e095e26c6cc22be432434536a4c8eceba51894d641de6653ba9d07e329c30ae1` |
| `rocketchat` | `credentials_required` | — | `2026-12-05T00:08:06.359368+00:00` | `no capture` |
| `mattermost` | `credentials_required` | — | `2026-12-05T00:08:06.429207+00:00` | `no capture` |
| `msteams` | `credentials_required` | — | `2026-12-05T00:08:06.496878+00:00` | `no capture` |
| `googlechat` | `credentials_required` | — | `2026-12-05T00:08:06.566233+00:00` | `no capture` |
| `webex` | `passed` | 1 | `2026-12-05T02:08:24.714898+00:00` | `b182201697230520b1541fb852da2bf5efcf79aee459d7394f3a2435b0f34676` |
| `twist` | `passed` | 1 | `2026-12-05T00:28:08.966985+00:00` | `5510dce33076b5d751a3c6a906faa269d4aabbe6df854f3a8615f9156e408f38` |
| `gitlab` | `passed` | 3 | `2026-12-05T00:08:06.771728+00:00` | `bc8f459fde3cc882a73e8c48ced833b41e400888fc9338fea6035f5b37e406dc` |
| `bitbucket` | `passed` | 3 | `2026-12-05T00:08:07.281920+00:00` | `7fb64329a8a68833cff829609d0008970dd184aa6106a9ce5ae5ad9fcfc90b11` |
| `codeberg` | `passed` | 3 | `2026-12-05T00:08:08.072128+00:00` | `0b473f6bedb29f2efc3e390911fdbfd61b169e6ee5b24452ff2751cbfdfc2019` |
| `huggingface` | `passed` | 3 | `2026-12-05T00:08:08.747812+00:00` | `4807a3d33e0306489d10f769d799978d0cc45ec5881986fd5c804b23af4419cd` |
| `npm` | `passed` | 3 | `2026-12-05T00:08:09.077535+00:00` | `157b4df5072cd6c5bd1a74b0c3b16899bc8c29fc2fcc8d6eb7f0493eede6f7c3` |
| `pypi` | `passed` | 3 | `2026-12-05T00:08:09.427314+00:00` | `9be9c43be809c058a95834ad03a65ec0be733338a1cfc3b51abff4b2b8b0ef94` |
| `cratesio` | `passed` | 3 | `2026-12-05T00:08:09.616170+00:00` | `59fd1528e6cabf559e61e4c2a4ddfab0c0d9d086ea46633b07c41c06e817a1c8` |
| `rubygems` | `passed` | 3 | `2026-12-05T00:08:10.642202+00:00` | `0ea67747ed9f9574a55cd76dbe8a44a47fc59240f57434a3b7dbbab2ee09ebf2` |
| `packagist` | `passed` | 3 | `2026-12-05T00:08:14.262146+00:00` | `5f6edb5def098c34249a5232148f1c8e6576596cb71ae4cbf3f8442a7b4b9d31` |
| `nuget` | `passed` | 3 | `2026-12-05T00:08:15.575095+00:00` | `65b24871cb1117e342111c636d9036bddf41683915e3d293ab0f6db6da66c03c` |
| `kalshi` | `passed` | 3 | `2026-12-05T00:08:16.250143+00:00` | `5e1e991bda3d8f49bd1ceeb6072b7bae6e15b1b1598153a2efdc7098c0b93237` |
| `metaculus` | `passed` | 3 | `2026-12-05T00:08:16.751216+00:00` | `ffcbb5f60165003780b34e705215586caa9e886db8c46bc4bebbdf73a7495ffc` |
| `predictit` | `passed` | 3 | `2026-12-05T00:08:17.885504+00:00` | `54256e0b1ff2cc35ee00a4f4dbd8f3e71f0c6ed8706350d1cdb99ec4af54b499` |
| `limitless` | `passed` | 3 | `2026-12-05T00:08:18.328259+00:00` | `689055b40017584d56be3ab80e8d4bae8da0dec6fbbc2045911e776c0a5296d0` |
| `coingecko` | `passed` | 1 | `2026-12-05T00:08:19.134211+00:00` | `67b54b3c6246837236224d6013daf7f8c46c66020d80d8a5c9abfeb18b4b74dd` |
| `coinbase` | `passed` | 1 | `2026-12-05T00:08:19.564369+00:00` | `c77432df6b7ab53b327937753146260801c5828d3ad398c41fb9de3dcbed12c2` |
| `kraken` | `passed` | 1 | `2026-12-05T00:08:19.746709+00:00` | `3748451f236d638b53983552bfb59ae7ea6fd0423bd5fee1d590eb60fd14ce1c` |
| `binance` | `passed` | 1 | `2026-12-05T00:08:19.949988+00:00` | `f7b4d70929f2bb9fe8f29b730ad3287dbd796148a688d2b07c8d6e9214e46ca5` |
| `bitstamp` | `passed` | 1 | `2026-12-05T00:08:20.347027+00:00` | `518e385988aaa67bbedc836f246417e0576b7810b2079dee42f680ac9adf5118` |
| `deribit` | `passed` | 1 | `2026-12-05T00:08:20.517772+00:00` | `3ac590dbf5c757dd379e71425fd2e99448ab5d6aa396dec47db131cc146b108f` |
| `wikidata` | `passed` | 3 | `2026-12-05T00:08:20.724946+00:00` | `a5f6a06869b6b5c70252e55a71bf8cd19b578223aeda2e1835f41b558e7cfc07` |
| `fandom` | `passed` | 3 | `2026-12-05T00:08:21.114443+00:00` | `0bf4a7ab7ed7878470d949f95feb890082b5f6ac6c37e13e8f3d947ca1ee5915` |
| `miraheze` | `passed` | 3 | `2026-12-05T00:08:21.449079+00:00` | `4fca5c987743d87ee592cf6182811187d9273a98ad86a41aebb481bfd216185d` |
| `wikigg` | `passed` | 3 | `2026-12-05T00:08:22.134806+00:00` | `2a3fceb91bb44df64b41a341201ec043ffb1eb22e908d2874258d0ab06c282bb` |
| `archwiki` | `passed` | 3 | `2026-12-05T00:08:22.543570+00:00` | `e4b5b6c4c16ddd65925177afde25ea48d3a1f2b026667875e62d5e36f150d41d` |
| `wikisource` | `passed` | 3 | `2026-12-05T00:19:37.409494+00:00` | `33e3f3e80b0cac56df2f71782ceb5a8a6865bccb777991ba5a4096424572b2d5` |
| `uesp` | `passed` | 3 | `2026-12-05T00:09:03.343967+00:00` | `0591097a192028258b154fe995bbb3cf2d75ebec58569b6f9a0f53147fdcd419` |
| `openstreetmap` | `passed` | 3 | `2026-12-05T00:09:03.682065+00:00` | `fb953cd30d6c955abb5367d74cddf74cd91f59cf736cb1bb3d1c16a8e60fdc7d` |
| `wiktionary` | `passed` | 3 | `2026-12-05T00:09:04.063967+00:00` | `8cd40bcbd54dbbaae741845a0d19e37473d1df05e5b34b869d2efe2ef7bb8155` |
| `commons` | `passed` | 3 | `2026-12-05T00:09:04.416215+00:00` | `2f7f802a12bbe8e233c56b0eb7f5967b2186747dc54be4e8a0d4768d7e00e9e0` |
| `wordpress` | `passed` | 3 | `2026-12-05T00:09:04.803369+00:00` | `d90b320bdb1825fc67b5d6bbbd03fbb6755c5476ed6e67101e608fb1b688c403` |
| `ghost` | `passed` | 3 | `2026-12-05T00:09:06.224987+00:00` | `c7a3c63bb75e8f0c5b0730abf8e8a47f0cc2f3e41f273da945d75e05e5500b70` |
| `medium` | `passed` | 3 | `2026-12-05T00:09:07.579188+00:00` | `136922901c1206e7ac5b94a3400e058d8e5239aa4b9cedac3ac55bb788429c53` |
| `devto` | `passed` | 3 | `2026-12-05T00:09:08.136449+00:00` | `1ebd7123f6985e854d5611259b1afdd1fb4a75bf8c24b7c68695ddfe327cc8fc` |
| `blogger` | `passed` | 3 | `2026-12-05T00:09:08.873026+00:00` | `b00ed2ae268eaf18c53c051e4cc920f82085bd7ffee49f67f75205ee9c536e1d` |
| `livejournal` | `passed` | 3 | `2026-12-05T00:09:09.707774+00:00` | `09fc236fd716186050625a5e6022c9ff81225a75cc27008ceea9a5a199232d6b` |
| `dreamwidth` | `passed` | 3 | `2026-12-05T00:09:10.838854+00:00` | `644b459350b7b6157ef45d16a5d00c121fa3ca51c3a7e9b345cb801b75723081` |
| `writeas` | `passed` | 3 | `2026-12-05T00:09:11.905826+00:00` | `a920c3582582c2007eb21ec0195eebddfe588c787e884adbea5c0695b9533bc2` |
| `bearblog` | `passed` | 3 | `2026-12-05T00:09:12.856290+00:00` | `d25d8ed664442297e86ba920a8147423af7e4bc279d319bb47ca826e094006bf` |
| `tumblr` | `passed` | 3 | `2026-12-05T00:09:13.083567+00:00` | `9b6576e3ea8cdddd2618ed77bc48940abe078ef297438f0c4f557906f1435374` |
