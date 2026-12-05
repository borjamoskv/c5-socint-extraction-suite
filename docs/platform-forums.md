# Forum integrations — 2026-12-05

Ten distinct forum/community services or software platforms are implemented. They are additional to the existing Reddit and Hacker News adapters. All ten returned real public data. A bounded list query returned three items for each platform; six additional individual-topic/question/thread checks also succeeded.

| Selector | Service/software | Live target | Items | Result |
| --- | --- | --- | --- | --- |
| `discourse` | Discourse | [https://meta.discourse.org/](https://meta.discourse.org/) | 3 | passed |
| `lemmy` | Lemmy | [https://lemmy.world/c/technology](https://lemmy.world/c/technology) | 3 | passed |
| `stackexchange` | Stack Exchange | [https://stackoverflow.com/questions/tagged/python](https://stackoverflow.com/questions/tagged/python) | 3 | passed |
| `lobsters` | Lobsters | [https://lobste.rs/newest](https://lobste.rs/newest) | 3 | passed |
| `slashdot` | Slashdot | [https://slashdot.org/](https://slashdot.org/) | 3 | passed |
| `4chan` | 4chan | [https://boards.4chan.org/sci/](https://boards.4chan.org/sci/) | 3 | passed |
| `nodebb` | NodeBB | [https://community.nodebb.org/recent](https://community.nodebb.org/recent) | 3 | passed |
| `flarum` | Flarum | [https://discuss.flarum.org/](https://discuss.flarum.org/) | 3 | passed |
| `tildes` | Tildes | [https://tildes.net/](https://tildes.net/) | 3 | passed |
| `lesswrong` | LessWrong | [https://www.lesswrong.com/](https://www.lesswrong.com/) | 3 | passed |

## Interface and scope

The module exposes `PLATFORMS`, `detect(url)` and `fetch(platform, url, limit, get)`. It uses the project HTTP callback and returns normalized `items`, source URLs, supplied authors and dates, item text and an explicit coverage description. Root/domain detection is conservative; select the platform explicitly for a custom Discourse, Lemmy, NodeBB or Flarum instance. The adapter does not prove which forum engine runs a custom domain.

| Platform | Supported reads | Limits |
| --- | --- | --- |
| Discourse | Root/latest listing and topic URLs | Latest listings contain topic titles and optional excerpts, not every post. A topic query uses only the returned post page. |
| Lemmy | Instance, community and post URLs | Lemmy v3 API; post bodies and supplied metrics, without comment expansion. |
| Stack Exchange | Community, question listing, tagged listing and question URLs | Questions with bodies; no answer/comment expansion. API backoff is an error and is not retried. |
| Lobsters | Homepage, newest and hottest listings | Story descriptions; linked article URLs remain separate from discussion URLs. |
| Slashdot | Homepage and public rss.slashdot.org feed URLs | RSS 1.0, RSS 2.0 or Atom feed content. Request no more often than once per 30 minutes. |
| 4chan | Board and thread URLs | Board opening posts or bounded thread posts; only the supplied text and metadata, no media downloads. |
| NodeBB | Root/recent listing and topic URLs | Latest-reply text is attributed to the reply author; topic author is retained separately. |
| Flarum | Forum root and discussion URLs | JSON:API first-post/user relationships; only public guest-visible records. |
| Tildes | Homepage, group and explicit Atom feed URLs | Publisher-provided topic feed entries, which may contain excerpts rather than full text. |
| LessWrong | Homepage and explicit feed.xml URLs | Public community feed; only documented view and karmaThreshold filters. No comment expansion. |

Responses are limited to at most 100 normalized items and never paginated automatically. Unknown authors/dates remain absent or null. Empty or malformed responses, HTTP errors, unsafe item links and API error objects are not converted into successful captures. There are no authentication or challenge bypasses.

## Findings and corrections

- Slashdot serves RDF/RSS 1.0 at its main feed. Treating it as RSS 2.0 would silently miss all entries. The adapter handles its namespaces and retains creator/date fields.
- NodeBB listing excerpts can come from the most recent reply, not the original topic author. The returned author/date/identifier now describe that reply; `topic_author` and `topic_id` preserve the topic context.
- Flarum relates authors and first posts through JSON:API included records. Records are joined by both type and ID, avoiding collisions between a user and post with the same numeric ID.
- Discourse `/t/123/4` addresses post 4 in topic 123; it must not be interpreted as topic 4. Both numeric and slug topic forms are covered by regression tests.
- MetaFilter and phpBB were evaluated as candidates but their tested public endpoints returned HTTP 403. They were not added or counted as working integrations; the failure records remain in the local evidence directory. LessWrong supplies the tenth integration.

## Verification

- 13 offline regression tests pass. Ruff and bytecode compilation pass for this module and its tests.
- Ten list/feed captures contain 30 normalized items and valid v2 seals. Six individual-target captures contain another 10 items and valid seals.
- Slashdot uses the body from the initial real request, normalized and sealed later without repeating the request. Its receipt retains the original response-capture time and normalization time. This respects the documented 30-minute feed interval; it is not presented as a fresh second request.
- All other final list captures were produced by a new real call through the completed adapter. No cookies or tokens were used.
- These observations sample the documented targets and returned pages, not all instances or all endpoints.

## Additional real topic checks

| Platform | Target | Returned items | Result |
| --- | --- | --- | --- |
| discourse | [https://meta.discourse.org/t/1](https://meta.discourse.org/t/1) | 1 | passed |
| lemmy | [https://lemmy.world/post/55216609](https://lemmy.world/post/55216609) | 1 | passed |
| stackexchange | [https://stackoverflow.com/questions/80020376/why-assert-never-raises-but-assert-type-doesnt](https://stackoverflow.com/questions/80020376/why-assert-never-raises-but-assert-type-doesnt) | 1 | passed |
| nodebb | [https://community.nodebb.org/topic/19365/widget-chat-compact-message-density-room-history-clearing-retention](https://community.nodebb.org/topic/19365/widget-chat-compact-message-density-room-history-clearing-retention) | 3 | passed |
| flarum | [https://discuss.flarum.org/d/40474-flarum-1822-released](https://discuss.flarum.org/d/40474-flarum-1822-released) | 1 | passed |
| 4chan | [https://boards.4chan.org/sci/thread/16646487#p16646487](https://boards.4chan.org/sci/thread/16646487#p16646487) | 3 | passed |

## Documentation sources

- [Discourse](https://docs.discourse.org/)
- [Lemmy](https://join-lemmy.org/api/)
- [Stack Exchange](https://api.stackexchange.com/docs/questions)
- [Lobsters](https://lobste.rs/about)
- [Slashdot](https://slashdot.org/faq/feeds.shtml)
- [4chan](https://github.com/4chan/4chan-API)
- [NodeBB](https://docs.nodebb.org/api/read/)
- [Flarum](https://docs.flarum.org/rest-api/)
- [Tildes](https://tildes.net/topics.atom)
- [LessWrong](https://www.lesswrong.com/posts/dzF8vSdDtmWjCBBDr/secrets-of-the-lesswrong-rss-feed)

## List-query receipts

- `discourse` — `2026-12-05T00:00:59.489382+00:00`; root `3cae3bf4ff590af4fa2c0638b2fa309c90aa0d47b0915baafe84c60e85ae3569`.
- `lemmy` — `2026-12-05T00:01:00.242504+00:00`; root `b78c918c7cde746a6236d1a323f2f6201f479c326353a2224dce722dcda6519f`.
- `stackexchange` — `2026-12-05T00:01:00.379492+00:00`; root `c537e30c1f33e932bc28f42187ffaba2f10a0ee4648669c4cf433923537a675f`.
- `lobsters` — `2026-12-05T00:01:00.635147+00:00`; root `ee7acefd00419d035cbb36d8cf5ec27c23fd0f268fdcdfd438ec49d55db776c0`.
- `slashdot` — `2026-12-04T23:54:29.399867+00:00`; root `5ae933385194ef7a596cae0f707ae6995178ebe36ec921435f498b0f9a55f147`.
- `4chan` — `2026-12-05T00:01:01.455496+00:00`; root `2975f9af7489bdeecf3335748f6185c19c751626f37202907206e91e33cb8c91`.
- `nodebb` — `2026-12-05T00:01:01.725357+00:00`; root `f2fddc12b977642c116cc3856ca1db11dc912be0670e1bf596d4148ba43ad086`.
- `flarum` — `2026-12-05T00:01:02.202985+00:00`; root `dcb8b2542f698c9d86c0ecac548b6b63bb48e65ae49d6b84d13cdf00a2fe745f`.
- `tildes` — `2026-12-05T00:01:02.815054+00:00`; root `388712f3e172c07bfd1de093725e547f54f9e4847b3fb03a6ab8a326edb28cac`.
- `lesswrong` — `2026-12-05T00:01:03.559439+00:00`; root `fc8755c3990044953e4c5e5dccbe1c75eef185a343f62a13711e85c515853b4d`.
