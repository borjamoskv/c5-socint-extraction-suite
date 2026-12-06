"""Read-only messaging adapters with explicit public and authenticated scopes."""
import base64
from datetime import datetime, timezone
import json
import os
import re
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit

from .feeds import _plain


def _spec(name, domains, example, docs, access, credentials, coverage):
    return dict(name=name, family='messaging', domains=domains, example_url=example,
                docs_url=docs, access=access, credentials_env=credentials, coverage=coverage)


PLATFORMS = {
    'discord': _spec('Discord', ['discord.com', 'discordapp.com'],
        'https://discord.com/api/v10/guilds/267624335836053506/widget.json',
        'https://docs.discord.com/developers/resources/message#get-channel-messages',
        'public', ['SOCINT_DISCORD_TOKEN'],
        'Public guild widget metadata; channel history requires an authorized bot and message-content permissions.'),
    'slack': _spec('Slack', ['slack.com'], 'https://slack.com/api/conversations.history',
        'https://docs.slack.dev/reference/methods/conversations.history/', 'token',
        ['SOCINT_SLACK_TOKEN'], 'Authorized channel history or an exact top-level message; thread replies are not expanded.'),
    'matrix': _spec('Matrix', ['matrix.org', 'matrix.to'],
        'https://matrix.org/_matrix/client/v3/publicRooms',
        'https://spec.matrix.org/latest/client-server-api/#get_matrixclientv3publicrooms',
        'public', ['SOCINT_MATRIX_TOKEN', 'SOCINT_MATRIX_BASE_URL'],
        'Public room directory metadata; readable room events require an authorized token. Encrypted events are not decrypted.'),
    'zulip': _spec('Zulip', ['zulipchat.com', 'chat.zulip.org'],
        'https://chat.zulip.org/', 'https://zulip.com/api/get-messages', 'public',
        ['SOCINT_ZULIP_EMAIL', 'SOCINT_ZULIP_API_KEY', 'SOCINT_ZULIP_BASE_URL'],
        'Web-public message history without sign-in; explicit API history requires operator credentials.'),
    'rocketchat': _spec('Rocket.Chat', ['open.rocket.chat'],
        'https://open.rocket.chat/channel/general',
        'https://developer.rocket.chat/apidocs/get-channel-history', 'instance_token',
        ['SOCINT_ROCKETCHAT_TOKEN', 'SOCINT_ROCKETCHAT_USER_ID', 'SOCINT_ROCKETCHAT_BASE_URL'],
        'Authorized channel history from the configured server.'),
    'mattermost': _spec('Mattermost', ['community.mattermost.com'],
        'https://community.mattermost.com/', 'https://docs.mattermost.com/api',
        'instance_token', ['SOCINT_MATTERMOST_TOKEN', 'SOCINT_MATTERMOST_BASE_URL'],
        'Authorized posts for a channel ID supplied by the operator.'),
    'msteams': _spec('Microsoft Teams', ['teams.microsoft.com', 'graph.microsoft.com'],
        'https://graph.microsoft.com/v1.0/me/chats',
        'https://learn.microsoft.com/en-us/graph/api/channel-list-messages?view=graph-rest-1.0',
        'token', ['SOCINT_TEAMS_TOKEN'],
        'Authorized channel messages for an operator-supplied team and channel; replies are not expanded.'),
    'googlechat': _spec('Google Chat', ['chat.google.com', 'chat.googleapis.com'],
        'https://chat.googleapis.com/v1/spaces',
        'https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/list',
        'token', ['SOCINT_GOOGLECHAT_TOKEN'], 'Authorized messages for an operator-supplied space.'),
    'webex': _spec('Webex', ['webexapis.com', 'web.webex.com'],
        'https://webexapis.com/v1/messages',
        'https://developer.webex.com/messaging/docs/api/v1/messages/list-messages',
        'token', ['SOCINT_WEBEX_TOKEN'], 'Authorized messages for an operator-supplied room.'),
    'twist': _spec('Twist', ['twist.com', 'api.twist.com'],
        'https://api.twist.com/api/v3/comments/get', 'https://developer.twist.com/v3/#get-all-comments',
        'token', ['SOCINT_TWIST_TOKEN'], 'Authorized comments for an operator-supplied thread.'),
}


def detect(url):
    host = (urlsplit(url).hostname or '').lower()
    for platform, spec in PLATFORMS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in spec['domains']):
            return platform
    return None


def _safe_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Messaging targets require HTTPS without embedded credentials')
    keys = parse_qs(parsed.query)
    if any(re.search(r'token|secret|password|api[_-]?key|authorization', key, re.I) for key in keys):
        raise ValueError('Credentials belong in environment variables, not target URLs')
    return parsed


def _require(*names):
    missing = [name for name in names if not os.environ.get(name, '').strip()]
    if missing:
        raise RuntimeError('credentials_required: configure ' + ', '.join(missing))
    values = [os.environ[name].strip() for name in names]
    if any(any(ord(character) < 32 for character in value) for value in values):
        raise ValueError('Credential configuration contains control characters')
    return values


def _origin(parsed):
    return parsed.scheme + '://' + parsed.netloc


def _instance(parsed, service):
    name = 'SOCINT_' + service + '_BASE_URL'
    base = _require(name)[0]
    configured = _safe_url(base)
    if configured.path not in ('', '/') or configured.query or configured.fragment:
        raise ValueError(name + ' must contain only an HTTPS origin')
    if (parsed.scheme, parsed.netloc.lower()) != (configured.scheme, configured.netloc.lower()):
        raise ValueError('Target origin does not match ' + name)
    return _origin(configured)


def _fixed_host(parsed, *domains):
    if not any(parsed.hostname == domain or parsed.hostname.endswith('.' + domain) for domain in domains):
        raise ValueError('Target host is not supported by this messaging adapter')


def _param(parsed, key, env=None):
    value = parse_qs(parsed.query).get(key, [None])[0]
    return value or (os.environ.get(env) if env else None)


def _target(value, name):
    if value is None or not str(value).strip():
        raise ValueError('target_required: supply ' + name)
    return str(value).strip()


def _json(get, url, headers=None):
    try:
        status, body, _ = get(url, headers=headers or {}, max_retries=0)
    except RuntimeError as exc:
        if re.search(r'HTTP (?:Error )?(?:401|403)\b', str(exc)):
            raise RuntimeError('credentials_required: upstream denied authenticated access') from exc
        raise
    if status in (401, 403):
        raise RuntimeError('credentials_required: upstream denied authenticated access')
    if not 200 <= status < 300:
        raise RuntimeError('Messaging API returned HTTP ' + str(status))
    data = json.loads(body)
    if not isinstance(data, (dict, list)):
        raise ValueError('Messaging API returned an invalid document')
    if isinstance(data, dict):
        error = data.get('error') or data.get('errcode') or data.get('error_code')
        if data.get('ok') is False or data.get('success') is False or data.get('result') == 'error' or error:
            if str(error) in ('not_authed', 'invalid_auth', 'token_revoked', 'M_MISSING_TOKEN', 'M_UNKNOWN_TOKEN'):
                raise RuntimeError('credentials_required: messaging API rejected credentials')
            raise RuntimeError('Messaging API reported an error')
    return data


def _list(data, key=None):
    value = data.get(key) if isinstance(data, dict) and key else data
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError('Messaging API did not return the expected record collection')
    return value


def _date(value, milliseconds=False):
    if value is None:
        return None
    if isinstance(value, str) and not re.fullmatch(r'\d+(?:\.\d+)?', value):
        return value
    try:
        return datetime.fromtimestamp(float(value) / (1000 if milliseconds else 1), timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def _item(identifier, url, text='', author=None, created_at=None, title=None, **extra):
    return dict(id=str(identifier) if identifier is not None else None, url=url, title=title,
                text=text or '', author=author, created_at=created_at, **extra)


def _result(platform, url, source, items, limit, metadata=False, public=False, kind='messages'):
    items = [item for item in items if item.get('id')][:limit]
    if not items:
        raise ValueError('No accessible messaging records were returned')
    if not metadata and not any(item.get('text') for item in items):
        raise ValueError('No readable message content returned; content may be unavailable or encrypted')
    text = '\n\n'.join(item.get('text') or item.get('title') or '' for item in items)
    return dict(platform=platform, family='messaging', type=kind, url=url, source_url=source,
                items=items, text=text, content=text,
                extraction_status='metadata_only' if metadata else ('public_api' if public else 'authenticated_api'),
                coverage=PLATFORMS[platform]['coverage'])


def _slack_target(parsed):
    """Resolve explicit selectors before considering an environment default."""
    query = parse_qs(parsed.query, keep_blank_values=True)
    for key in ('channel', 'cid', 'latest', 'oldest', 'inclusive', 'limit', 'thread_ts'):
        if key in query and (len(query[key]) != 1 or not query[key][0]):
            raise ValueError('Slack URL contains an ambiguous or empty selector')
    archive = re.fullmatch(r'/archives/([CGD][A-Z0-9]+)(?:/p(\d{7,}))?/?', parsed.path)
    client = re.fullmatch(r'/client/[^/]+/([CGD][A-Z0-9]+)/?', parsed.path)
    message_ts = None
    if archive or client:
        channel = (archive or client).group(1)
        if archive and archive.group(2):
            digits = archive.group(2)
            message_ts = digits[:-6] + '.' + digits[-6:]
        if any(query.get(key, [channel])[0] != channel for key in ('channel', 'cid')):
            raise ValueError('Slack URL contains conflicting channel selectors')
    elif parsed.path in ('', '/', '/api/conversations.history'):
        channel = _target(_param(parsed, 'channel', 'SOCINT_SLACK_CHANNEL_ID'), 'Slack channel ID')
    else:
        raise ValueError('Unsupported Slack URL; use a channel URL or a top-level message permalink')
    if not re.fullmatch(r'[CGD][A-Z0-9]+', channel):
        raise ValueError('Invalid Slack channel ID')
    timestamps = [query[key][0] for key in ('oldest', 'latest') if key in query]
    if timestamps:
        if any(not re.fullmatch(r'\d+\.\d{6}', stamp) for stamp in timestamps):
            raise ValueError('Invalid Slack message timestamp')
        if len(set(timestamps + ([message_ts] if message_ts else []))) != 1:
            raise ValueError('Slack URL contains conflicting message selectors')
        if query.get('inclusive') != ['true'] or query.get('limit') != ['1']:
            raise ValueError('Slack timestamp URLs require inclusive=true and limit=1')
        message_ts = timestamps[0]
    if 'thread_ts' in query and query['thread_ts'][0] != message_ts:
        raise ValueError('Slack thread replies require conversations.replies; they are not channel-history messages')
    return channel, message_ts


def _slack(parsed, url, limit, get):
    _fixed_host(parsed, 'slack.com')
    token = _require('SOCINT_SLACK_TOKEN')[0]
    channel, message_ts = _slack_target(parsed)
    params = {'channel': channel, 'limit': min(limit, 100)}
    if message_ts:
        params.update(oldest=message_ts, latest=message_ts, inclusive='true', limit=1)
    endpoint = 'https://slack.com/api/conversations.history'
    source = endpoint + '?' + urlencode(params)
    rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}), 'messages')
    if message_ts and (len(rows) != 1 or str(rows[0].get('ts')) != message_ts):
        raise ValueError('Slack response does not match the requested message')
    items = [_item(row.get('ts'), endpoint + '?' + urlencode({'channel': channel, 'latest': row.get('ts'),
                   'inclusive': 'true', 'limit': 1}), row.get('text'), row.get('user') or row.get('bot_id'),
                   _date(row.get('ts'))) for row in rows]
    return _result('slack', url, source, items, limit, kind='message' if message_ts else 'messages')


def _discord(parsed, url, limit, get):
    _fixed_host(parsed, 'discord.com', 'discordapp.com')
    widget = re.fullmatch(r'/api/(?:v\d+/)?guilds/(\d+)/widget\.json', parsed.path)
    if widget:
        guild = widget.group(1)
        source = 'https://discord.com/api/v10/guilds/' + guild + '/widget.json'
        data = _json(get, source)
        if not isinstance(data, dict) or str(data.get('id')) != guild or not data.get('name'):
            raise ValueError('Discord widget does not identify the requested guild')
        # Member lists and generated invites are intentionally not retained.
        channels = _list(data, 'channels')
        items = [_item(channel.get('id'), 'https://discord.com/channels/' + guild + '/' + str(channel.get('id')),
                       title=channel.get('name')) for channel in channels]
        if not items:
            items = [_item(guild, source, title=data['name'], presence_count=data.get('presence_count'))]
        result = _result('discord', url, source, items, limit, metadata=True, public=True, kind='guild_widget')
        result['guild_name'] = data['name']
        return result
    token = _require('SOCINT_DISCORD_TOKEN')[0]
    channel_match = re.fullmatch(r'/channels/(\d+)/(\d+)(?:/(\d+))?/?', parsed.path)
    api_match = re.fullmatch(r'/api/(?:v\d+/)?channels/(\d+)/messages(?:/(\d+))?/?', parsed.path)
    if not channel_match and not api_match and re.match(r'/(?:api/(?:v\d+/)?)?channels/', parsed.path):
        raise ValueError('Unsupported Discord URL; use a channel or numeric message permalink')
    channel = channel_match.group(2) if channel_match else api_match.group(1) if api_match else None
    message = channel_match.group(3) if channel_match else api_match.group(2) if api_match else None
    channel = _target(channel or _param(parsed, 'channel', 'SOCINT_DISCORD_CHANNEL_ID'), 'Discord channel ID')
    if not channel.isdigit():
        raise ValueError('Discord channel ID must be numeric')
    endpoint = 'https://discord.com/api/v10/channels/' + channel + '/messages'
    source = endpoint + '/' + message if message else endpoint + '?' + urlencode({'limit': min(limit, 100)})
    data = _json(get, source, {'Authorization': 'Bot ' + token})
    if message:
        if not isinstance(data, dict) or str(data.get('id')) != message or str(data.get('channel_id')) != channel:
            raise ValueError('Discord response does not identify the requested message and channel')
        records = [data]
    else:
        records = _list(data)
    items = [_item(row.get('id'), endpoint + '/' + str(row.get('id')),
                   row.get('content'), (row.get('author') or {}).get('id'), row.get('timestamp')) for row in records]
    return _result('discord', url, source, items, limit, kind='message' if message else 'messages')


def _matrix(parsed, url, limit, get):
    if parsed.path.rstrip('/') in ('', '/_matrix/client/v3/publicRooms'):
        source = _origin(parsed) + '/_matrix/client/v3/publicRooms?' + urlencode({'limit': min(limit, 100)})
        rows = _list(_json(get, source), 'chunk')
        items = [_item(row.get('room_id'), 'https://matrix.to/#/' + quote(row.get('canonical_alias') or row.get('room_id', ''), safe=''),
                       row.get('topic'), title=row.get('name') or row.get('canonical_alias'),
                       member_count=row.get('num_joined_members')) for row in rows]
        return _result('matrix', url, source, items, limit, metadata=True, public=True, kind='room_directory')
    token = _require('SOCINT_MATRIX_TOKEN')[0]
    base = _instance(parsed, 'MATRIX')
    match = re.fullmatch(r'/_matrix/client/v3/rooms/([^/]+)/messages', parsed.path)
    room = _target(unquote(match.group(1)) if match else _param(parsed, 'room', 'SOCINT_MATRIX_ROOM_ID'), 'Matrix room ID')
    source = base + '/_matrix/client/v3/rooms/' + quote(room, safe='') + '/messages?' + urlencode({'dir': 'b', 'limit': min(limit, 100)})
    rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}), 'chunk')
    items = [_item(row.get('event_id'), 'https://matrix.to/#/' + quote(room, safe='') + '/' + quote(row.get('event_id', ''), safe=''),
                   (row.get('content') or {}).get('body'), row.get('sender'), _date(row.get('origin_server_ts'), True))
             for row in rows if row.get('type') == 'm.room.message']
    return _result('matrix', url, source, items, limit)


def _zulip(parsed, url, limit, get):
    channel = _param(parsed, 'channel', 'SOCINT_ZULIP_CHANNEL')
    public = parsed.path.rstrip('/') != '/api/v1/messages'
    if public:
        base = _origin(parsed)
        headers = {}
        narrow = [{'operator': 'channel', 'operand': channel}] if channel else [{'operator': 'channels', 'operand': 'web-public'}]
        path = '/json/messages'
    else:
        email, key = _require('SOCINT_ZULIP_EMAIL', 'SOCINT_ZULIP_API_KEY')
        base = _instance(parsed, 'ZULIP')
        headers = {'Authorization': 'Basic ' + base64.b64encode((email + ':' + key).encode()).decode()}
        narrow = [{'operator': 'channel', 'operand': _target(channel, 'Zulip channel name')}]
        path = '/api/v1/messages'
    params = {'anchor': 'newest', 'num_before': min(limit, 100), 'num_after': 0,
              'narrow': json.dumps(narrow), 'apply_markdown': 'false'}
    source = base + path + '?' + urlencode(params)
    rows = _list(_json(get, source, headers), 'messages')
    items = [_item(row.get('id'), base + '/#narrow/near/' + str(row.get('id')),
                   _plain(row.get('content')) if row.get('content_type') == 'text/html' else row.get('content'),
                   row.get('sender_full_name'), _date(row.get('timestamp')), row.get('subject'),
                   channel=row.get('display_recipient')) for row in rows]
    return _result('zulip', url, source, items, limit, public=public)


def fetch(platform, url, limit, get):
    if platform not in PLATFORMS:
        raise ValueError('Unknown messaging platform')
    if limit < 1:
        raise ValueError('Messaging limit must be positive')
    parsed = _safe_url(url)
    if platform == 'discord':
        return _discord(parsed, url, limit, get)
    if platform == 'matrix':
        return _matrix(parsed, url, limit, get)
    if platform == 'zulip':
        return _zulip(parsed, url, limit, get)
    if platform == 'slack':
        return _slack(parsed, url, limit, get)
    if platform == 'rocketchat':
        token, user = _require('SOCINT_ROCKETCHAT_TOKEN', 'SOCINT_ROCKETCHAT_USER_ID')
        base = _instance(parsed, 'ROCKETCHAT')
        match = re.fullmatch(r'/channel/([^/]+)', parsed.path)
        room_id = _param(parsed, 'roomId', 'SOCINT_ROCKETCHAT_ROOM_ID')
        room_name = unquote(match.group(1)) if match else _param(parsed, 'roomName', 'SOCINT_ROCKETCHAT_ROOM_NAME')
        room = {'roomId': room_id} if room_id else {'roomName': _target(room_name, 'Rocket.Chat room ID or name')}
        source = base + '/api/v1/channels.history?' + urlencode(dict(room, count=min(limit, 100)))
        rows = _list(_json(get, source, {'X-Auth-Token': token, 'X-User-Id': user}), 'messages')
        items = [_item(row.get('_id'), base + '/channel/' + quote(room_name or row.get('rid', ''), safe='') + '?msg=' + quote(str(row.get('_id')), safe=''),
                       row.get('msg'), (row.get('u') or {}).get('username'), row.get('ts')) for row in rows]
    elif platform == 'mattermost':
        token = _require('SOCINT_MATTERMOST_TOKEN')[0]
        base = _instance(parsed, 'MATTERMOST')
        match = re.fullmatch(r'/api/v4/channels/([^/]+)/posts', parsed.path)
        channel = _target(match.group(1) if match else _param(parsed, 'channel', 'SOCINT_MATTERMOST_CHANNEL_ID'), 'Mattermost channel ID')
        source = base + '/api/v4/channels/' + quote(channel, safe='') + '/posts?' + urlencode({'page': 0, 'per_page': min(limit, 100)})
        data = _json(get, source, {'Authorization': 'Bearer ' + token})
        if not isinstance(data, dict) or not isinstance(data.get('order'), list) or not isinstance(data.get('posts'), dict):
            raise ValueError('Mattermost did not return an ordered post collection')
        rows = [data['posts'][key] for key in data['order'] if key in data['posts']]
        items = [_item(row.get('id'), base + '/pl/' + quote(str(row.get('id')), safe=''), row.get('message'),
                       row.get('user_id'), _date(row.get('create_at'), True)) for row in rows]
    elif platform == 'msteams':
        _fixed_host(parsed, 'teams.microsoft.com', 'graph.microsoft.com')
        token = _require('SOCINT_TEAMS_TOKEN')[0]
        match = re.fullmatch(r'/v1\.0/teams/([^/]+)/channels/([^/]+)/messages', parsed.path)
        team = _target(unquote(match.group(1)) if match else _param(parsed, 'team', 'SOCINT_TEAMS_TEAM_ID'), 'Teams team ID')
        channel = _target(unquote(match.group(2)) if match else _param(parsed, 'channel', 'SOCINT_TEAMS_CHANNEL_ID'), 'Teams channel ID')
        source = 'https://graph.microsoft.com/v1.0/teams/' + quote(team, safe='') + '/channels/' + quote(channel, safe='') + '/messages?' + urlencode({'$top': min(limit, 50)})
        rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}), 'value')
        items = []
        for row in rows:
            body = row.get('body') or {}
            sender = (row.get('from') or {}).get('user') or (row.get('from') or {}).get('application') or {}
            items.append(_item(row.get('id'), row.get('webUrl') or source.split('?')[0] + '/' + str(row.get('id')),
                               _plain(body.get('content')) if body.get('contentType') == 'html' else body.get('content'),
                               sender.get('displayName') or sender.get('id'), row.get('createdDateTime'), row.get('subject')))
    elif platform == 'googlechat':
        _fixed_host(parsed, 'chat.google.com', 'chat.googleapis.com')
        token = _require('SOCINT_GOOGLECHAT_TOKEN')[0]
        match = re.fullmatch(r'/v1/spaces/([^/]+)(?:/messages)?', parsed.path)
        space = _target(match.group(1) if match else _param(parsed, 'space', 'SOCINT_GOOGLECHAT_SPACE_ID'), 'Google Chat space ID')
        source = 'https://chat.googleapis.com/v1/spaces/' + quote(space.removeprefix('spaces/'), safe='') + '/messages?' + urlencode({'pageSize': min(limit, 100), 'orderBy': 'create_time desc'})
        rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}), 'messages')
        items = [_item(row.get('name'), 'https://chat.googleapis.com/v1/' + str(row.get('name')),
                       row.get('text'), (row.get('sender') or {}).get('displayName') or (row.get('sender') or {}).get('name'),
                       row.get('createTime')) for row in rows]
    elif platform == 'webex':
        _fixed_host(parsed, 'webexapis.com', 'web.webex.com')
        token = _require('SOCINT_WEBEX_TOKEN')[0]
        room = _target(_param(parsed, 'roomId', 'SOCINT_WEBEX_ROOM_ID'), 'Webex room ID')
        source = 'https://webexapis.com/v1/messages?' + urlencode({'roomId': room, 'max': min(limit, 100)})
        rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}), 'items')
        items = [_item(row.get('id'), 'https://webexapis.com/v1/messages/' + quote(str(row.get('id')), safe=''),
                       row.get('text') or row.get('markdown'), row.get('personId'), row.get('created')) for row in rows]
    else:  # Twist
        _fixed_host(parsed, 'twist.com')
        token = _require('SOCINT_TWIST_TOKEN')[0]
        thread = _target(_param(parsed, 'thread_id', 'SOCINT_TWIST_THREAD_ID'), 'Twist thread ID')
        if not thread.isdigit():
            raise ValueError('Twist thread ID must be numeric')
        source = 'https://api.twist.com/api/v3/comments/get?' + urlencode({'thread_id': thread, 'limit': min(limit, 100), 'order_by': 'desc'})
        rows = _list(_json(get, source, {'Authorization': 'Bearer ' + token}))
        items = [_item(row.get('id'), 'https://api.twist.com/api/v3/comments/getone?' + urlencode({'id': row.get('id')}),
                       row.get('content'), row.get('creator'), _date(row.get('posted_ts'))) for row in rows]
    return _result(platform, url, source, items, limit)
