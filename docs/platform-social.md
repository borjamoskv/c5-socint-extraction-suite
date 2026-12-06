# Social and microblogging integrations

This family adds ten distinct platforms. The federated entries are **Pixelfed, Akkoma, Misskey and Friendica**, not four instances of Mastodon. Initial NodeInfo checks identified `pleroma.envs.net` as **Akkoma 3.20.1**, `friendica.world` as **Friendica 2026.05**, and `misskey.io` as **Misskey 2026.7.0-io**; the hostname alone is not software identification. Custom instances require an explicit platform selector.

## Supported operations

| Selector | Operation | Authentication |
| --- | --- | --- |
| `tiktok` | Metadata for a video owned by the authorized user, through Display API | `SOCINT_TIKTOK_ACCESS_TOKEN`, `video.list` scope |
| `flickr` | Public photo feed by NSID or tags | None |
| `deviantart` | Artwork oEmbed metadata | None |
| `pixelfed` | Public local timeline or `/p/user/ID` status | `SOCINT_PIXELFED_ACCESS_TOKEN` and matching `SOCINT_PIXELFED_ORIGIN` |
| `akkoma` | Public local timeline or `/notice/ID` status | None on the tested instance |
| `misskey` | Public local notes or `/notes/ID` | None on the tested instance |
| `friendica` | Public local timeline or `/api/v1/statuses/ID` | None on the tested instance |
| `linkedin` | Own authenticated name and member identifier through OIDC | `SOCINT_LINKEDIN_ACCESS_TOKEN`; openid/profile access |
| `pinterest` | Authorized account Pins or a specific `/pin/ID` | `SOCINT_PINTEREST_ACCESS_TOKEN`; applicable Pin read access |
| `threads` | Own app-scoped posts | `SOCINT_THREADS_ACCESS_TOKEN`; threads_basic |

```bash
socint --platform flickr --url "https://www.flickr.com/services/feeds/photos_public.gne?tags=nature" --limit 3 --format json
socint --platform akkoma --url https://pleroma.envs.net --limit 3 --format json
socint --platform misskey --url https://misskey.io --limit 3 --format json
```

For LinkedIn, Pinterest and Threads, use the documented `/me` example URL to explicitly request the authorized account. An arbitrary public profile is never silently replaced with the token owner. TikTok only returns videos belonging to the authorized user. Credentials belong in the process environment; do not put them in target URLs, examples or output artifacts. Pixelfed tokens are bound to an exact HTTPS origin before sending them.

## Real checks — December 5, 2026 (Europe/Madrid)

| Platform | Target | Observed adapter result | Items |
| --- | --- | --- | --- |
| TikTok | [https://www.tiktok.com/@scout2015/video/6718335390845095173](https://www.tiktok.com/@scout2015/video/6718335390845095173) | `credentials_required` | No capture |
| Flickr | [https://www.flickr.com/services/feeds/photos_public.gne?tags=nature](https://www.flickr.com/services/feeds/photos_public.gne?tags=nature) | `public_feed` | 3 |
| DeviantArt | [https://www.deviantart.com/team/art/Fella-Celebrates-100k-971957229](https://www.deviantart.com/team/art/Fella-Celebrates-100k-971957229) | `metadata_only` | 1 |
| Pixelfed | [https://pixelfed.social](https://pixelfed.social) | `credentials_required` | No capture |
| Akkoma | [https://pleroma.envs.net](https://pleroma.envs.net) | `public_api` | 3 |
| Misskey | [https://misskey.io](https://misskey.io) | `public_api` | 3 |
| Friendica | [https://friendica.world](https://friendica.world) | `public_api` | 3 |
| LinkedIn | [https://www.linkedin.com/me](https://www.linkedin.com/me) | `credentials_required` | No capture |
| Pinterest | [https://www.pinterest.com/me](https://www.pinterest.com/me) | `credentials_required` | No capture |
| Threads | [https://www.threads.com/me](https://www.threads.com/me) | `credentials_required` | No capture |

Five integrations returned real source records: four text/metadata collections and DeviantArt artwork metadata. The five successful captures contain 13 items and verify against their v2 Merkle roots. Five authenticated integrations remain unverified without operator credentials; this is **not** a ten-platform live pass.

Actual unauthenticated endpoint probes returned HTTP 401 for Pixelfed, LinkedIn and Pinterest, HTTP 400 / OAuth error 190 for Threads, and HTTP 401 / `access_token_invalid` for TikTok Display API. The normal adapter detects missing environment variables before network access. Those errors are distinct from successful public captures.

TikTok public oEmbed returned HTTP 200, but only a player iframe, dimensions and an echoed video ID. The current official example shows the same shape. That result cannot establish that the video exists or provide its title/caption/author. The adapter therefore uses authorized Display API reads and refuses player-only payloads instead of fabricating social evidence. DeviantArt oEmbed returns actual title, author and publication date, and is labelled `metadata_only`; its signed image URLs are not copied into normalized records.

The first local capture harness called `seal_evidence` without assigning its returned copy. It reported five `invalid seal` failures despite successful extraction. That local harness error was corrected and the failed summary preserved separately; it was not an upstream adapter failure.

## Validation

28 offline tests cover host validation, missing credentials without requests, origin binding, API errors, empty results, visibility filtering, exact status/note/Pin IDs, source timestamps, authenticated query shapes, control-character rejection without token disclosure, exact Flickr photostream targets and metadata limits. Tests use synthetic values and do not claim authenticated service verification. Ruff and bytecode compilation pass.

## Receipts

- flickr: `2026-12-05T00:01:31.896499+00:00`; root `b7d3acd7ddf418c3dbdd4317f2cbbd5edc268af6ac6377803dab2cf9bf1dd903`.
- deviantart: `2026-12-05T00:01:31.896268+00:00`; root `66c98ea592d8d0ba35dff2b7dcc93304408705ff9c11c0717f69e5bc72ea1feb`.
- akkoma: `2026-12-05T00:01:32.457947+00:00`; root `cab3a5ef5be3acb7cfa3b3d96a42369021263674d43cf98a3117aa6c950e2314`.
- misskey (initial normalization; incomplete renote evidence): `2026-12-05T00:01:32.688604+00:00`; root `6eca0f2920e780d61151a1431e2c14bc29dd94bd877239778b2370fdad6d5599`.
- friendica: `2026-12-05T00:01:32.710848+00:00`; root `2631a5d02934ca357040ef08e1dc4e33b87f5de55e594165fa5a2d0d730aa26a`.

## Primary documentation

- [TikTok Display API video query](https://developers.tiktok.com/doc/tiktok-api-v2-video-query/) and [current oEmbed response](https://developers.tiktok.com/docs/en/embed-videos)
- [Flickr public feeds](https://www.flickr.com/services/feeds/docs/photos_public/)
- [DeviantArt oEmbed](https://deviantart.readme.io/docs/oembed)
- [Pixelfed timelines](https://developers.pixelfed.org/api/timelines)
- [Akkoma API](https://docs.akkoma.dev/stable/backend/API/)
- [Misskey local timeline implementation](https://github.com/misskey-dev/misskey/blob/develop/packages/backend/src/server/api/endpoints/notes/local-timeline.ts)
- [Friendica Mastodon-compatible API](https://wiki.friendi.ca/docs/api-mastodon)
- [LinkedIn OIDC userinfo](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2)
- [Pinterest OpenAPI specification](https://github.com/pinterest/api-description/blob/main/v5/openapi.yaml)
- [Threads post retrieval](https://developers.facebook.com/documentation/threads/retrieve-and-discover-posts/retrieve-posts)

## Misskey normalization correction

The initial normalizer retained renote IDs but discarded nested note content. The later common-validator review correctly rejected a capture containing only such references. The correction preserves source-supplied nested `renote` records and `attachments` links, with original authors and dates separate from the resharing account. A bare renote ID, private nested note or truly empty note is not accepted as usable content. No additional notes or media are fetched.

The stored initial raw response was reprocessed offline, preserving its original capture timestamp, and explicitly labelled `stored_response_replay`. Earlier sealed artifacts remain unchanged. This replay contains three usable notes including one nested renote with an actual media link.

- Corrected replay: source captured `2026-12-04T23:55:58Z`; normalized `2026-12-05T00:15:59.377547+00:00`; root `f2c4595c46c2224003666a1e6249884f915b7885d39babf50f48a0d8cb9e1180`.
