# Ten additional blog platforms — 2026-12-05

This first expansion adds ten public-feed integrations. Each was exercised through the real CLI with a limit of three posts. These are ten publishing platforms, not ten accounts on one service. The original 11 adapter families are documented separately.

| Platform | Public target | Result | Posts | Format |
| --- | --- | --- | --- | --- |
| WordPress | [https://wordpress.org/news/](https://wordpress.org/news/) | passed | 3 | rss2 |
| Ghost | [https://ghost.org/changelog/](https://ghost.org/changelog/) | passed | 3 | rss2 |
| Medium | [https://medium.com/@medium](https://medium.com/@medium) | passed | 3 | rss2 |
| DEV Community | [https://dev.to](https://dev.to) | passed | 3 | rss2 |
| Blogger | [https://blogger.googleblog.com](https://blogger.googleblog.com) | passed | 3 | rss2 |
| LiveJournal | [https://ohnotheydidnt.livejournal.com](https://ohnotheydidnt.livejournal.com) | passed | 3 | rss2 |
| Dreamwidth | [https://dw-news.dreamwidth.org](https://dw-news.dreamwidth.org) | passed | 3 | rss2 |
| Write.as | [https://write.as/blog](https://write.as/blog) | passed | 3 | rss2 |
| Bear Blog | [https://herman.bearblog.dev](https://herman.bearblog.dev) | passed | 3 | atom |
| Tumblr | [https://engineering.tumblr.com](https://engineering.tumblr.com) | passed | 3 | rss2 |

## Scope

Entries retain publisher-provided identifiers, URLs, titles, authors where present, original dates and text. `content_scope` distinguishes feed content, descriptions and summaries; even `feed_content` is not a guarantee of the complete article. There is no comment, historical backfill, private-post or paywall access. Empty feeds, HTML login pages, unsafe links, entity declarations and malformed XML are rejected. HTTP 429 remains an error.

Managed hostnames are detected automatically. For a self-hosted or custom-domain publication, select `--platform` explicitly. Supply a publication/archive URL or a public feed URL, not an individual article URL. An explicit feed URL preserves filters. A platform selector applies the publisher route; it does not remotely attest which CMS runs a custom domain.

A Hashnode candidate returned HTTP 429 during discovery. It is not included in the ten integrations and was not retried through a mirror.

## Reproduce

```bash
python3 scripts/check_live.py --live --targets tests/blog_targets.json --output-dir blog-check-new
python3 -m unittest discover -s tests -v
```

All ten live checks passed with three posts each and valid v2 seals. The combined offline suite contains 52 tests, including RSS/Atom namespaces, duplicate and unsafe entries, content scope, routing, CLI sealing and export coverage. The legacy 40-check suite runs inside it.

## References

- [WordPress feed example](https://wordpress.org/documentation/article/rss-block/)
- [Ghost public feeds](https://ghost.org/help/where-can-i-find-my-rss-feed/)
- [Medium feed coverage](https://help.medium.com/hc/en-us/articles/214874118-Using-RSS-feeds-of-profiles-publications-and-topics/)
- [Blogger feed formats](https://support.google.com/blogger/answer/97933)
- [Bear Blog RSS and Atom](https://docs.bearblog.dev/rss-and-atom-feeds/)
- [Write.as subscription methods](https://write.as/blog/subscribe)

## Capture receipts

- wordpress: `2026-12-04T23:37:20.795374+00:00`; root `d38ced96aaddfcb4e5c69bbcd9fd2d61e1f4559e623bd06ab477f3f56bdc8f77`.
- ghost: `2026-12-04T23:37:21.786604+00:00`; root `61022f76ff3a1d01b07a91f7e04ce1f35ed73fbcf19f9e81e3071e134aac528b`.
- medium: `2026-12-04T23:37:22.137975+00:00`; root `c1667c1a32fa699e3b56bebb7fcf29a37ea10e708a8bbc76fd0f8c9d49e5f65b`.
- devto: `2026-12-04T23:37:23.127427+00:00`; root `dec0fe9bd18497d01e911b8a5b321227f65b4b8f84864134d9ceb73f0a58ed6f`.
- blogger: `2026-12-04T23:37:23.349604+00:00`; root `a6b9ebc431d90543d2c2bdb40c3ac7bff0f37ff6f91f5a0f670df42541f15cd2`.
- livejournal: `2026-12-04T23:37:24.360121+00:00`; root `9236b35d8f79a9bf719bbc31b43a82bf6825028855f4a510153ae0fda753e990`.
- dreamwidth: `2026-12-04T23:37:24.880271+00:00`; root `f559a14b9b6d0a9484687f5b7a44bf9d240b0f3f1fee467ad98a895ea89e6db7`.
- writeas: `2026-12-04T23:37:26.781735+00:00`; root `e183d9f0263cec7f6d02b23405c1ee9db808cf1b3faed42e8d7ddbbd83078afa`.
- bearblog: `2026-12-04T23:37:27.672776+00:00`; root `482292b355922df260d196efad6e54831d646aaa3012942533596a7cc412578a`.
- tumblr: `2026-12-04T23:37:27.839085+00:00`; root `a7e002ab0a09a538b49b7e9d65238d3a1fc4c8711ceeff52c1d916a178112d23`.
