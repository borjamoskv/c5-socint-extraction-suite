# Video platforms — live verification on 2026-12-05

Ten new independent services provide video metadata through native public endpoints. All ten targets below returned a real, titled video record. Each normalized capture was sealed and verified. `metadata_only` is a successful metadata extraction, not a transcript or media download.

| Platform | Target | Result | Records |
| --- | --- | --- | --- |
| Vimeo | [Public video](https://vimeo.com/76979871) | metadata_only | 1 |
| Dailymotion | [Public video](https://www.dailymotion.com/video/x84qh53) | metadata_only | 1 |
| PeerTube | [Public video](https://framatube.org/w/9yYT9axUFap2FiT2QKL73Z) | metadata_only | 1 |
| Odysee | [Public video](https://odysee.com/odysee:7a416c44a6888d94fe045241bbac055c726332aa) | metadata_only | 1 |
| Rumble | [Public video](https://rumble.com/embed/v2g83rt/) | metadata_only | 1 |
| Bilibili | [Public video](https://www.bilibili.com/video/BV1gk4y1w7vn) | metadata_only | 1 |
| Coub | [Public video](https://coub.com/view/341gml) | metadata_only | 1 |
| Streamable | [Public video](https://streamable.com/hn8hq) | metadata_only | 1 |
| Internet Archive | [Public video](https://archive.org/details/BigBuckBunny_328) | metadata_only | 1 |
| TED | [Public video](https://www.ted.com/talks/ken_robinson_do_schools_kill_creativity) | metadata_only | 1 |

## Operation and limits

- Vimeo, Odysee, Rumble, Coub, Streamable and TED use provider-native oEmbed. Embed HTML is never treated as content or rendered; no third-party oEmbed proxy is used.
- Dailymotion uses its observed public video metadata endpoint, retaining source timestamps, duration and views. Its current oEmbed documentation requires a player configuration for embedding; this adapter does not generate an embed.
- PeerTube uses the selected instance’s native video endpoint. Use `--platform peertube` for other instances; only known example hosts are auto-detected. Federated records may retain a different canonical origin, while `source_url` records the instance queried.
- Bilibili uses an observed public web endpoint, not a documented stable developer API. A JSON error code, including HTTP 200 with `code=-404`, is an extraction failure. The captured ID must match the requested ID.
- Internet Archive accepts only records classified as `movies`; ordinary books and collections are rejected.
- All entries preserve available source metadata and retain missing dates/authors as null. Descriptions remain `video_metadata`, never captions. No comments, media bytes, private content or historical backfill are fetched.
- Limits greater than one still return one record for an individual video URL.

## Reproduced failures and decisions

- An old Bilibili sample (`BV1GJ411x7h7`) returned JSON error `-404`; a current public Blender tutorial was selected and succeeded. Error handling is covered by a regression test.
- Rumble’s homepage returned HTTP 403. Its registered native oEmbed endpoint independently returned public metadata; no browser challenge, premium stream or media URL was accessed.
- A Coub hot-timeline discovery request returned an empty list; extraction instead targets a concrete publicly indexed video and rejects empty metadata.
- A Twitch unauthenticated Helix request returned HTTP 401. Twitch is not included in this ten-platform set; TED supplies a verified public integration without credentials.
- An initial local capture harness ignored the copy returned by `seal_evidence`, incorrectly marking every successful fetch as a seal failure. That run remains in `family-video/live-final`; the corrected harness and capture receipts are in `family-video/live-final-v2`. The adapter code was not responsible for this harness error.

## Verification

- 13 offline tests pass, covering the ten providers, strict URL/host checks, safe metadata extraction, API application errors, resource-identity checks, zero-valued metrics, absent fields and rate-limit propagation.
- Ruff and bytecode compilation pass for the new module and tests.
- Every final live capture contains exactly one record and verifies its v2 seal.

## Example

```bash
socint --platform vimeo --url https://vimeo.com/76979871 --format json
socint --platform peertube --url https://framatube.org/w/9yYT9axUFap2FiT2QKL73Z --format json
```

## Sources

- [Vimeo oEmbed](https://developer.vimeo.com/api/oembed/videos)
- [Dailymotion migration and public metadata example](https://developers.dailymotion.com/v0/reference/migration-guide-new-embed-endpoint)
- [Dailymotion current oEmbed requirements](https://developers.dailymotion.com/v0/docs/embed-with-oembed)
- [PeerTube REST API](https://docs.joinpeertube.org/api-rest-reference.html)
- [Provider-submitted oEmbed registry](https://oembed.com/providers.json)
- [Streamable read-only API](https://streamable-support.zendesk.com/hc/en-us/articles/35415672400916-API-Documentation)
- [Internet Archive metadata reads](https://archive.org/developers/md-read.html)
- [Bilibili observed public metadata response](https://api.bilibili.com/x/web-interface/view?bvid=BV1gk4y1w7vn)

## Capture receipts

- vimeo: `2026-12-05T00:00:56.725033+00:00`; `metadata_only`; root `e9733ff2cc2293def3bb319b5a25ec574c53af58954541ed7d7fe19d8799a6ad`.
- dailymotion: `2026-12-05T00:00:56.725509+00:00`; `metadata_only`; root `3768105e0e4d855e71f613acc9bc77f4adbe2bf124f0f2ec609fe362d60a28a0`.
- peertube: `2026-12-05T00:00:56.725704+00:00`; `metadata_only`; root `54c585862ef4e22d702b7f93cb3143a66dfcb0c8cdfecc273119e18d06d907a3`.
- odysee: `2026-12-05T00:00:56.830515+00:00`; `metadata_only`; root `f01c741f2c2ac67d3c3cba419151085f9e137fb6727d628e0d7b1b60438d3f6c`.
- rumble: `2026-12-05T00:00:56.874643+00:00`; `metadata_only`; root `3405a8889a77ec87d73f3d570913314d0380e17236e4b7e7c680aa0de5009267`.
- bilibili: `2026-12-05T00:00:57.048323+00:00`; `metadata_only`; root `5f2308175f7235830f3b4d7f61105b303e7d5024da0edec48f0b7fdd13472f48`.
- coub: `2026-12-05T00:00:57.092250+00:00`; `metadata_only`; root `320d54b86963a8fcf4fd42b6f934dc5cc8ed04c2e5b240a0e39cc10f25f6ce43`.
- streamable: `2026-12-05T00:00:57.108924+00:00`; `metadata_only`; root `0824856ade02913692b2f4aefeae139b67bb7e2465dc690be7b523f1a2f95cbd`.
- internetarchive: `2026-12-05T00:00:57.359223+00:00`; `metadata_only`; root `04f87c7f1cd7d6d6700803a99a3543ae7f9423bdad55d860aef1d59b3baa812e`.
- ted: `2026-12-05T00:00:57.434837+00:00`; `metadata_only`; root `d010a13a33ca2eb509055d8991de5a223f7ddbee810babdc0d35abd090f7a5f3`.
