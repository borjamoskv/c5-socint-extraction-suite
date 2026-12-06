# Messaging platforms

Ten additional services are implemented with standard-library, read-only adapters. Telegram remains in the original suite and is not counted here. The adapters do not create accounts, join rooms, send messages, bypass authentication or attempt decryption. The separate operator-authorized setup below created a one-member test workspace and controlled content for live validation.

## Live observations — 2026-12-05

| Service | Actual observation | Coverage established |
| --- | --- | --- |
| Discord | Public Python Discord guild widget: HTTP 200; three channels normalized and sealed | Channel metadata, not message content |
| Matrix | matrix.org public room directory: HTTP 200; three rooms normalized and sealed | Directory metadata, not message content |
| Zulip | chat.zulip.org web-public history: HTTP 200; three messages normalized and sealed | Public message text, author, topic and timestamp |
| Slack | Initially `not_authed`; later exact control message returned with an installed internal bot | Real authenticated read in a dedicated bot-only channel |
| Rocket.Chat | Public server history endpoint: HTTP 401; no token configured | Authentication boundary only |
| Mattermost | Canonical current-user endpoint: HTTP 401; no token configured | Authentication boundary only |
| Microsoft Teams | Microsoft Graph current-user chats: HTTP 401 | Authentication boundary only |
| Google Chat | Space listing endpoint: HTTP 401 | Authentication boundary only |
| Webex | Initially HTTP 401; later exact control message returned with a personal developer token | Real authenticated read in a one-member test room |
| Twist | Initially HTTP 403 without credentials; later one controlled comment returned through authenticated v3 API | Real authenticated read in an operator-owned, one-member test workspace |

The initial three public captures verify their v2 Merkle seals. Seven integrations initially stopped with `credentials_required:`; separate unauthenticated probes are not history tests. Subsequent authorized Twist, Webex and Slack tests returned and sealed exact control content. Four integrations still lack authenticated live history validation: Rocket.Chat, Mattermost, Microsoft Teams and Google Chat.

The first Mattermost diagnostic used a channel name where the API needs a channel ID and returned 404. The adapter now requires an actual ID, either in the API URL or in `SOCINT_MATTERMOST_CHANNEL_ID`; a canonical `/api/v4/users/me/teams` probe independently returned 401. Webex and Twist unauthenticated probes did not identify a real accessible room/thread. Their responses establish only the missing-authentication boundary.

## Public modes

```bash
socint --platform discord --url 'https://discord.com/api/v10/guilds/267624335836053506/widget.json' --limit 3 --format json
socint --platform matrix --url 'https://matrix.org/_matrix/client/v3/publicRooms' --limit 3 --format json
socint --platform zulip --url 'https://chat.zulip.org/' --limit 3 --format json
```

Discord exports widget channel names/IDs only; it does not retain widget member lists or generated invites. Matrix exports the server's published room directory. Neither is represented as message extraction. Zulip defaults to the explicit `channels = web-public` narrow, never a user's personal feed. Use `?channel=NAME` to narrow Zulip public messages to a selected channel. No OAuth credentials are silently applied to public modes.

## Authorized message history

Supply credentials through the process environment and choose only channels the operator is authorized to read. Do not put credentials in target URLs. The adapter does not obtain, refresh, request or expand scopes for tokens. The initial checks had no credentials; the later Twist and Webex validations used operator-owned personal test tokens, and Slack used an installed internal bot token.

| Service | Credential variables | Target |
| --- | --- | --- |
| Discord | `SOCINT_DISCORD_TOKEN` (bot token) | `https://discord.com/channels/GUILD_ID/CHANNEL_ID`; or `SOCINT_DISCORD_CHANNEL_ID` |
| Slack | `SOCINT_SLACK_TOKEN` | Channel archive/client URL, `?channel=CHANNEL_ID`, or `SOCINT_SLACK_CHANNEL_ID` |
| Matrix | `SOCINT_MATRIX_TOKEN`, `SOCINT_MATRIX_BASE_URL` | `https://SERVER/_matrix/client/v3/rooms/ROOM_ID/messages`; or `SOCINT_MATRIX_ROOM_ID` on a non-directory API target |
| Zulip | `SOCINT_ZULIP_EMAIL`, `SOCINT_ZULIP_API_KEY`, `SOCINT_ZULIP_BASE_URL` | `https://SERVER/api/v1/messages?channel=NAME`; or `SOCINT_ZULIP_CHANNEL` |
| Rocket.Chat | `SOCINT_ROCKETCHAT_TOKEN`, `SOCINT_ROCKETCHAT_USER_ID`, `SOCINT_ROCKETCHAT_BASE_URL` | `/channel/NAME`, `?roomId=ID`, `SOCINT_ROCKETCHAT_ROOM_ID` or `SOCINT_ROCKETCHAT_ROOM_NAME` |
| Mattermost | `SOCINT_MATTERMOST_TOKEN`, `SOCINT_MATTERMOST_BASE_URL` | `/api/v4/channels/CHANNEL_ID/posts`; or `SOCINT_MATTERMOST_CHANNEL_ID` |
| Microsoft Teams | `SOCINT_TEAMS_TOKEN` | Graph `/v1.0/teams/TEAM_ID/channels/CHANNEL_ID/messages`; or `SOCINT_TEAMS_TEAM_ID` plus `SOCINT_TEAMS_CHANNEL_ID` |
| Google Chat | `SOCINT_GOOGLECHAT_TOKEN` | `/v1/spaces/SPACE_ID/messages`; or `SOCINT_GOOGLECHAT_SPACE_ID` |
| Webex | `SOCINT_WEBEX_TOKEN` | `/v1/messages?roomId=ROOM_ID`; or `SOCINT_WEBEX_ROOM_ID` |
| Twist | `SOCINT_TWIST_TOKEN` | `/api/v3/comments/get?thread_id=THREAD_ID`; or `SOCINT_TWIST_THREAD_ID` |

The catalog examples for authenticated-only services identify the service, not an operator's workspace. Tokens alone are insufficient: operator-owned target IDs must also be supplied. Self-hosted `BASE_URL` settings contain an HTTPS origin without a path. Authenticated requests are rejected if the target origin differs, preventing a token from being forwarded to an arbitrary instance. Redirect credential protections are supplied by the common HTTP transport.

Discord message permalinks (`/channels/GUILD_ID/CHANNEL_ID/MESSAGE_ID`) and specific-message API URLs fetch exactly that message. The response message ID and channel ID must match; malformed permalinks cannot fall back to an environment-selected channel. Channel URLs continue to return a bounded recent history. Discord history requires channel/history permissions and the applicable message-content intent. Slack needs conversation-history scopes. Matrix events are limited to readable `m.room.message` content; encrypted events are not decoded. Zulip API requests use a specific operator-selected channel. Rocket.Chat requires membership or channel-preview permission. Other services require their official OAuth/token scopes and access to the selected target. A 401/403 or API authorization error remains an error; HTTP 429 is never followed by a mirror retry.

## Twist token setup and lifecycle

For an operator-owned test account, the documented UI route is [Twist App Management](https://twist.com/app_console) → [create a general integration](https://twist.com/app_console/create_app) → integration details → OAuth section → personal test token. This is a supported development credential, not a browser-session token. Its authority is the signed-in user and it has **full scope access**; it must not be described as a read-only token. Configure it only through `SOCINT_TWIST_TOKEN`, with the chosen `SOCINT_TWIST_THREAD_ID`.

For a restricted OAuth integration, the adapter's known-thread comment request needs `comments:read`. Discovery would separately require `threads:read`, `channels:read` or `workspaces:read` as used. The adapter does not need write scopes. The OAuth flow uses a registered redirect URL, a validated state value and a code exchange. See the [official authorization, scopes and testing documentation](https://developer.twist.com/v3/#authorization). A subsequent live CLI read used this setup and matched the exact control comment. The first chosen onboarding thread was empty and correctly failed; this failed attempt remains in the local audit history.

Twist's [official homepage](https://twist.com/) announces closure on **March 1, 2027**. The [migration guidance](https://twist.com/help/articles/move-your-team-from-twist-to-todoist-comms-cAhB9a6GO) names Todoist Comms as its replacement. This integration targets the existing Twist v3 API; it does not claim Todoist Comms compatibility or availability beyond Twist's retirement. No workspace migration is performed by this adapter.

## Data and validation

Messages retain source IDs, URLs, author identifiers/names, supplied text and source timestamps. Missing values are not replaced with invented people or dates. API response collections are validated, content limits are applied locally as well as requested upstream, and malformed, empty or unreadable message content fails. No thread expansion, attachment downloads, global private-workspace enumeration or complete-history guarantee is provided.

The offline tests cover all ten authenticated response shapes, the three public modes, missing credentials, target-host checks, bound instance origins, credentials in URLs/control characters, rate limits, empty and malformed responses and encrypted Matrix events. Authenticated tests use synthetic fixtures and do not claim remote service availability.

## Official sources

- [Discord message API](https://docs.discord.com/developers/resources/message#get-channel-messages) and [guild widget](https://docs.discord.com/developers/resources/guild#get-guild-widget)
- [Slack conversation history](https://docs.slack.dev/reference/methods/conversations.history/)
- [Matrix public directory and client API](https://spec.matrix.org/latest/client-server-api/#get_matrixclientv3publicrooms)
- [Zulip message history](https://zulip.com/api/get-messages) and [public access](https://zulip.com/help/public-access-option)
- [Rocket.Chat channel history](https://developer.rocket.chat/apidocs/get-channel-history)
- [Mattermost API](https://docs.mattermost.com/api)
- [Microsoft Teams channel messages](https://learn.microsoft.com/en-us/graph/api/channel-list-messages?view=graph-rest-1.0)
- [Google Chat message listing](https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/list)
- [Webex messages](https://developer.webex.com/messaging/docs/api/v1/messages/list-messages)
- [Twist comment listing](https://developer.twist.com/v3/#get-all-comments)

## Capture receipts

- discord: `2026-12-05T00:02:25.063352+00:00`; status `metadata_only`; root `71b30c92577c0db60a0c8cb4877074ef08c47df35df177a32dc224e6a2e3aac6`.
- slack: `2026-12-05T00:02:25.568371+00:00`; status `credentials_required`; root `no capture`.
- matrix: `2026-12-05T00:02:25.568426+00:00`; status `metadata_only`; root `6d48efe82e25b03223967791122c804c6ed9ccc357f34712791e01b87a2f4f0a`.
- zulip: `2026-12-05T00:02:25.752420+00:00`; status `public_api`; root `5df64235345c067bb0132fbda60af1c7efafe6f565b672fe194280fd63ed617f`.
- rocketchat: `2026-12-05T00:02:26.820549+00:00`; status `credentials_required`; root `no capture`.
- mattermost: `2026-12-05T00:02:26.820587+00:00`; status `credentials_required`; root `no capture`.
- msteams: `2026-12-05T00:02:26.820601+00:00`; status `credentials_required`; root `no capture`.
- googlechat: `2026-12-05T00:02:26.820616+00:00`; status `credentials_required`; root `no capture`.
- webex: `2026-12-05T00:02:26.820627+00:00`; status `credentials_required`; root `no capture`.
- twist: `2026-12-05T00:02:26.820638+00:00`; status `credentials_required`; root `no capture`.

## Authenticated Twist follow-up

At `2026-12-05T00:28:08.966985+00:00`, the installed adapter returned one controlled comment from an operator-owned one-member workspace. The content was created specifically for this test; it is not organic third-party conversation. The live read verified root `5510dce33076b5d751a3c6a906faa269d4aabbe6df854f3a8615f9156e408f38`. Credentials, account email and private workspace identifiers are excluded from this public report.

## Authenticated Webex and Slack follow-up

Webex used the official personal developer token, which expires after 12 hours. The account identity and one-member room membership were verified before a separate setup request created the control message. Mac Maestro transferred the token using the visible copy control; the earlier isolated clipboard failure remains recorded.

Slack used an internal app created through the official app-manifest API after email verification. The bot was installed only in the test workspace with `channels:history`, `channels:read`, `channels:join`, `channels:manage` and `chat:write`. Setup created a dedicated channel and verified that its sole member was the test bot before posting the marker. The adapter only read history; the token itself also grants the listed setup/write capabilities. Native browser control supplemented Mac Maestro where dropdown actions did not retain their selection.

- webex: `2026-12-05T02:08:24.714898+00:00`; status `passed`; 1 records; exact marker verified; root `b182201697230520b1541fb852da2bf5efcf79aee459d7394f3a2435b0f34676`.
- slack: `2026-12-05T02:31:35.640955+00:00`; status `passed`; 2 records; exact marker verified; root `f767cc3c4dcb26812de6f696b51875b264ba0a5bd539afe58ad69b11b163f726`.
