# Code and developer platforms

The ten integrations below read four code/model repository services and six independent package registries. Codeberg is counted once; Gitea/Forgejo software instances are not counted as additional platforms. Package metadata is not described as source-code extraction or social engagement.

| Selector | Service | Example | Coverage |
| --- | --- | --- | --- |
| `gitlab` | [GitLab](https://docs.gitlab.com/api/commits/) | [https://gitlab.com/gitlab-org/gitlab](https://gitlab.com/gitlab-org/gitlab) | Public project commit metadata and messages; no source checkout. |
| `bitbucket` | [Bitbucket](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/) | [https://bitbucket.org/atlassian/bitbucket-upload-file](https://bitbucket.org/atlassian/bitbucket-upload-file) | Public repository commit metadata and messages; no source checkout. |
| `codeberg` | [Codeberg](https://codeberg.org/api/swagger) | [https://codeberg.org/forgejo/forgejo](https://codeberg.org/forgejo/forgejo) | Public repository commit metadata and messages; no source checkout. |
| `huggingface` | [Hugging Face](https://huggingface.co/docs/hub/api) | [https://huggingface.co/openai-community/gpt2](https://huggingface.co/openai-community/gpt2) | Public model, dataset or Space commit metadata and messages; main branch. |
| `npm` | [npm](https://docs.npmjs.com/cli/commands/npm-view/) | [https://www.npmjs.com/package/express](https://www.npmjs.com/package/express) | Published package/version metadata; package code is not downloaded. |
| `pypi` | [PyPI](https://docs.pypi.org/api/json/) | [https://pypi.org/project/requests/](https://pypi.org/project/requests/) | Package release metadata with uploaded files; package code is not downloaded. |
| `cratesio` | [crates.io](https://crates.io/data-access) | [https://crates.io/crates/serde](https://crates.io/crates/serde) | Crate version metadata including publisher, date and checksum; no code download. |
| `rubygems` | [RubyGems](https://guides.rubygems.org/rubygems-org-api/) | [https://rubygems.org/gems/rails](https://rubygems.org/gems/rails) | Gem version metadata and summaries; no code download. |
| `packagist` | [Packagist](https://packagist.org/apidoc) | [https://packagist.org/packages/monolog/monolog](https://packagist.org/packages/monolog/monolog) | Composer package release metadata; expands minified fields; no code download. |
| `nuget` | [NuGet](https://learn.microsoft.com/en-us/nuget/api/registration-base-url-resource) | [https://www.nuget.org/packages/Newtonsoft.Json](https://www.nuget.org/packages/Newtonsoft.Json) | Package registration/version metadata in the SemVer1-compatible registration view; no code download. |

## Operation and limitations

- Use the public repository/package page URL shown above. GitLab nested namespaces and `/-/` UI suffixes are recognized. Hugging Face model, dataset and Space repositories use the `main` branch. Package URLs with version suffixes are rejected rather than silently querying a different version.
- Requests are public, read-only JSON API operations. No credentials, account changes, repository clones, package downloads or code execution are involved. Access-denied, malformed, empty and rate-limited responses fail; there are no mirror fallbacks.
- `--limit` caps normalized output, with a maximum of 100. Some providers return a full package manifest or a registration page before the adapter selects the requested items. This is not a full historical backfill.
- Supplied authors, timestamps, hashes and digests are retained. Absent values remain null. Package publisher fields are provider-supplied metadata, not authenticated identity claims. PyPI author/summary metadata belongs to the current package record and is labelled accordingly.
- Packagist Composer 2 metadata uses inherited fields; the adapter expands these and handles `__unset` before normalizing each release.
- NuGet uses the documented uncompressed SemVer1-compatible registration view. SemVer2-only packages/versions are outside this adapter's stated coverage. Latest registration pages are selected first; the result preserves the API's version ordering.

## Real-service checks — 2026-12-05

All ten integrations returned three real items each (30 total) in the final network check. Every normalized capture was sealed and verified using the project's v2 evidence format. This is one sampled public target per service, not exhaustive endpoint validation or an uptime guarantee.

| Service | Status | Items | UTC time | Merkle root |
| --- | --- | --- | --- | --- |
| gitlab | passed | 3 | `2026-12-05T00:01:04.551367+00:00` | `22768a62139fed6fd34c3465e770c8b92c18aa13e0eac64f566c924267f49312` |
| bitbucket | passed | 3 | `2026-12-05T00:01:04.907662+00:00` | `9ca2da98d0b7d8e2ee74ac489a6b52c8d0848c07c0a641a621e03260826ca0c4` |
| codeberg | passed | 3 | `2026-12-05T00:01:05.885166+00:00` | `0eb0916e14006b2a0c28a6033e55095d7e9962c731662d95d098280504e0e1c9` |
| huggingface | passed | 3 | `2026-12-05T00:01:06.926290+00:00` | `d8dfdc7688999f726482d44fe86458bc482d33eff735a798683b53cb823b1055` |
| npm | passed | 3 | `2026-12-05T00:01:07.129675+00:00` | `133ff7de1ce3aadb9f269430cd1e7963983a535f26d1d281155d679629cf957f` |
| pypi | passed | 3 | `2026-12-05T00:01:07.337560+00:00` | `99b020fa38000c8bd699c15d0b6ccf72a5d0972dc3c57dc95cfc7ac8555de781` |
| cratesio | passed | 3 | `2026-12-05T00:01:07.467599+00:00` | `200dd812d26c13a428c77534b4aa96b05c539f99f178f9ac8d59ebd4a8170445` |
| rubygems | passed | 3 | `2026-12-05T00:01:08.425309+00:00` | `b5e0d66a0675efcb59a3ec3f6a24840425539560a5d43388d51047da499ee6b5` |
| packagist | passed | 3 | `2026-12-05T00:01:08.596852+00:00` | `d49259775ee8788f097892fba06cbb10db8ae1a8204b0994306cdc5c1519f889` |
| nuget | passed | 3 | `2026-12-05T00:01:08.869573+00:00` | `92a421fb4e35276bdd6b8e2d5ee518e476f68a6ac59080da5e7307c96f5f7c9e` |

## Failures found and corrected

- The initial Bitbucket target `pypy/pypy` returned HTTP 404. The public official `atlassian/bitbucket-upload-file` repository returned commit data and is the reproducible target. The original failed probe remains in local evidence.
- The initial crates.io version-list URL with pagination returned HTTP 400. The canonical crate detail endpoint supplies version records; the adapter reads it and applies the output limit.
- Hugging Face's actual commit-author objects use `user`, not `name`. The first normalized captures lost those authors. The parser and regression test were corrected, and the final captures verify that supplied authors are retained.
- Packagist's minified version entries omit inherited fields. Expansion is covered by a test that verifies inherited descriptions and author removal via `__unset`.

## Offline verification

Thirteen unittest tests cover all ten response shapes, strict target routing, scoped npm packages, inherited metadata, missing release fields, unsafe URLs, bounded output, external NuGet registration pages and transport failure propagation. Ruff and bytecode compilation pass.

```bash
python3 -m unittest discover -s tests -p test_platform_code.py -v
python3 -m py_compile src/socint/platform_code.py tests/test_platform_code.py
ruff check src/socint/platform_code.py tests/test_platform_code.py
```
