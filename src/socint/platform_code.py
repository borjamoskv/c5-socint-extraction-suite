"""Read public repository commits and developer package release metadata."""
import json
import re
from urllib.parse import quote, unquote, urlsplit


def _platform(name, domain, example, docs, coverage):
    return {'name': name, 'family': 'code', 'domains': [domain],
            'example_url': example, 'docs_url': docs, 'access': 'public',
            'coverage': coverage}


PLATFORMS = {
    'gitlab': _platform('GitLab', 'gitlab.com', 'https://gitlab.com/gitlab-org/gitlab',
                        'https://docs.gitlab.com/api/commits/', 'Public project commit metadata and messages; no source checkout.'),
    'bitbucket': _platform('Bitbucket', 'bitbucket.org', 'https://bitbucket.org/atlassian/bitbucket-upload-file',
                           'https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/',
                           'Public repository commit metadata and messages; no source checkout.'),
    'codeberg': _platform('Codeberg', 'codeberg.org', 'https://codeberg.org/forgejo/forgejo',
                          'https://codeberg.org/api/swagger', 'Public repository commit metadata and messages; no source checkout.'),
    'huggingface': _platform('Hugging Face', 'huggingface.co', 'https://huggingface.co/openai-community/gpt2',
                             'https://huggingface.co/docs/hub/api', 'Public model, dataset or Space commit metadata and messages; main branch.'),
    'npm': _platform('npm', 'npmjs.com', 'https://www.npmjs.com/package/express',
                     'https://docs.npmjs.com/cli/commands/npm-view/', 'Published package/version metadata; package code is not downloaded.'),
    'pypi': _platform('PyPI', 'pypi.org', 'https://pypi.org/project/requests/',
                      'https://docs.pypi.org/api/json/', 'Package release metadata with uploaded files; package code is not downloaded.'),
    'cratesio': _platform('crates.io', 'crates.io', 'https://crates.io/crates/serde',
                          'https://crates.io/data-access', 'Crate version metadata including publisher, date and checksum; no code download.'),
    'rubygems': _platform('RubyGems', 'rubygems.org', 'https://rubygems.org/gems/rails',
                          'https://guides.rubygems.org/rubygems-org-api/', 'Gem version metadata and summaries; no code download.'),
    'packagist': _platform('Packagist', 'packagist.org', 'https://packagist.org/packages/monolog/monolog',
                           'https://packagist.org/apidoc', 'Composer package release metadata; expands minified fields; no code download.'),
    'nuget': _platform('NuGet', 'nuget.org', 'https://www.nuget.org/packages/Newtonsoft.Json',
                       'https://learn.microsoft.com/en-us/nuget/api/registration-base-url-resource',
                       'Package registration/version metadata in the SemVer1-compatible registration view; no code download.'),
}
_REGISTRIES = {'npm', 'pypi', 'cratesio', 'rubygems', 'packagist', 'nuget'}


def detect(url):
    host = (urlsplit(url).hostname or '').lower()
    for platform, spec in PLATFORMS.items():
        if host in (spec['domains'][0], 'www.' + spec['domains'][0]):
            return platform
    return None


def _target(platform, url):
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or parsed.port not in (None, 80, 443):
        raise ValueError('Use a public platform HTTP(S) URL without credentials')
    if detect(url) != platform:
        raise ValueError('Target host does not match the selected code platform')
    parts = [unquote(x) for x in parsed.path.strip('/').split('/') if x]
    if any(x in ('.', '..') or '/' in x or '\\' in x for x in parts):
        raise ValueError('Invalid project/package path')
    if platform == 'gitlab':
        if '-' in parts:
            parts = parts[:parts.index('-')]
        if len(parts) < 2:
            raise ValueError('Use a GitLab project URL, including its namespace')
    elif platform in ('bitbucket', 'codeberg'):
        if len(parts) != 2:
            raise ValueError('Use an owner/repository URL')
    elif platform == 'huggingface':
        kind = parts.pop(0) if parts and parts[0] in ('datasets', 'spaces') else 'models'
        if len(parts) not in (1, 2):
            raise ValueError('Use a Hugging Face model, dataset or Space repository URL')
        return '/'.join(parts), kind
    else:
        prefix = {'npm': 'package', 'pypi': 'project', 'cratesio': 'crates',
                  'rubygems': 'gems', 'packagist': 'packages', 'nuget': 'packages'}[platform]
        if not parts or parts.pop(0) != prefix:
            raise ValueError('Use the public package page URL')
        expected = 2 if platform == 'packagist' or (platform == 'npm' and parts and parts[0].startswith('@')) else 1
        if len(parts) != expected:
            raise ValueError('Use a package URL without a version suffix')
    resource = '/'.join(parts)
    if platform in ('gitlab', 'bitbucket', 'codeberg') and resource.endswith('.git'):
        resource = resource[:-4]
    if not resource:
        raise ValueError('Missing project/package name')
    return resource, None


def _json(get, url):
    _, body, _ = get(url, timeout=15, max_retries=0, headers={'Accept': 'application/json'})
    data = json.loads(body)
    if not isinstance(data, (dict, list)):
        raise ValueError('Expected structured API data')
    if isinstance(data, dict) and (data.get('error') or data.get('errors')):
        raise ValueError('Code platform returned an API error')
    return data


def _rows(data, key=None):
    rows = data.get(key) if key and isinstance(data, dict) else data if key is None else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError('API returned an invalid item collection')
    return rows


def _author(value):
    if isinstance(value, dict):
        return next((value[key] for key in ('name', 'display_name', 'login', 'user')
                     if isinstance(value.get(key), str) and value[key]), None)
    if isinstance(value, list):
        names = [_author(item) for item in value]
        return ', '.join(name for name in names if name) or None
    return value if isinstance(value, str) else None


def _item(identifier, url, title=None, text=None, author=None, created_at=None, **extra):
    return dict(id=str(identifier) if identifier is not None else None, url=url,
                title=title or '', text=text or '', author=_author(author), created_at=created_at, **extra)


def _commits(platform, resource, kind, limit, get):
    path = quote(resource, safe='/')
    if platform == 'gitlab':
        source = f'https://gitlab.com/api/v4/projects/{quote(resource, safe="")}/repository/commits?per_page={min(limit, 100)}'
        rows = _rows(_json(get, source))
        items = [_item(row.get('id'), row.get('web_url'), row.get('title'), row.get('message'),
                       row.get('author_name'), row.get('created_at')) for row in rows[:limit]]
    elif platform == 'bitbucket':
        source = f'https://api.bitbucket.org/2.0/repositories/{path}/commits?pagelen={min(limit, 100)}'
        rows = _rows(_json(get, source), 'values')
        items = []
        for row in rows[:limit]:
            author = row.get('author') or {}
            name = _author(author.get('user')) or re.sub(r'\s*<[^>]*>\s*$', '', author.get('raw') or '') or None
            message = row.get('message') or ''
            items.append(_item(row.get('hash'), row.get('links', {}).get('html', {}).get('href'),
                               message.splitlines()[0] if message else '', message, name, row.get('date')))
    elif platform == 'codeberg':
        source = f'https://codeberg.org/api/v1/repos/{path}/commits?limit={min(limit, 50)}'
        rows = _rows(_json(get, source))
        items = []
        for row in rows[:limit]:
            commit = row.get('commit') or {}
            message = commit.get('message') or ''
            items.append(_item(row.get('sha'), row.get('html_url'),
                               message.splitlines()[0] if message else '', message,
                               commit.get('author'), (commit.get('author') or {}).get('date') or row.get('created')))
    else:
        source = f'https://huggingface.co/api/{kind}/{path}/commits/main?limit={min(limit, 100)}'
        rows = _rows(_json(get, source))
        prefix = '' if kind == 'models' else kind + '/'
        items = [_item(row.get('id'), f'https://huggingface.co/{prefix}{path}/commit/{quote(str(row.get("id") or ""), safe="")}',
                       row.get('title'), row.get('message') or row.get('title'), row.get('authors'),
                       row.get('date')) for row in rows[:limit]]
    return source, items


def _npm(resource, limit, get):
    source = 'https://registry.npmjs.org/' + quote(resource, safe='@')
    data = _json(get, source)
    if not isinstance(data, dict) or data.get('name') != resource or not isinstance(data.get('versions'), dict):
        raise ValueError('npm package identity or versions missing')
    times = data.get('time') or {}
    versions = sorted(data['versions'], key=lambda version: times.get(version) or '', reverse=True)
    items = []
    for version in versions[:limit]:
        row = data['versions'][version]
        items.append(_item(resource + '@' + version, f'https://www.npmjs.com/package/{quote(resource, safe="@/")}/v/{quote(version, safe="")}',
                           f'{resource} {version}', row.get('description'), row.get('author'), times.get(version),
                           version=version, integrity=(row.get('dist') or {}).get('integrity')))
    return source, items


def _pypi(resource, limit, get):
    source = f'https://pypi.org/pypi/{quote(resource, safe="")}/json'
    data = _json(get, source)
    info = data.get('info') or {}
    def normal(name):
        return re.sub(r'[-_.]+', '-', name).lower()
    if not info.get('name') or normal(info['name']) != normal(resource) or not isinstance(data.get('releases'), dict):
        raise ValueError('PyPI package identity or releases missing')
    rows = []
    for version, files in data['releases'].items():
        if not files:
            continue
        if not isinstance(files, list) or not all(isinstance(file, dict) for file in files):
            raise ValueError('Invalid PyPI release files')
        dates = [file.get('upload_time_iso_8601') or file.get('upload_time') for file in files]
        published = min((date for date in dates if date), default=None)
        rows.append((published or '', version, files))
    rows.sort(reverse=True)
    items = []
    for date, version, files in rows[:limit]:
        items.append(_item(resource + '==' + version, f'https://pypi.org/project/{quote(resource, safe="")}/{quote(version, safe="")}/',
                           f'{info["name"]} {version}', info.get('summary'), info.get('author'), date or None,
                           version=version, author_scope='current_package_metadata',
                           files=[{'filename': file.get('filename'), 'sha256': (file.get('digests') or {}).get('sha256'),
                                   'yanked': file.get('yanked')} for file in files]))
    return source, items


def _cratesio(resource, limit, get):
    source = f'https://crates.io/api/v1/crates/{quote(resource, safe="")}'
    data = _json(get, source)
    if not isinstance(data, dict) or (data.get('crate') or {}).get('id') != resource:
        raise ValueError('crates.io crate identity missing')
    rows = _rows(data, 'versions')
    items = [_item(row.get('id'), f'https://crates.io/crates/{quote(resource, safe="")}/{quote(row.get("num") or "", safe="")}',
                   f'{resource} {row.get("num")}', row.get('description'), row.get('published_by'), row.get('created_at'),
                   version=row.get('num'), checksum=row.get('checksum'), yanked=row.get('yanked')) for row in rows[:limit]]
    return source, items


def _rubygems(resource, limit, get):
    source = f'https://rubygems.org/api/v1/versions/{quote(resource, safe="")}.json'
    rows = _rows(_json(get, source))
    items = [_item(resource + '-' + str(row.get('number')) + '-' + str(row.get('platform')),
                   f'https://rubygems.org/gems/{quote(resource, safe="")}/versions/{quote(row.get("number") or "", safe="")}',
                   f'{resource} {row.get("number")}', row.get('summary') or row.get('description'), row.get('authors'),
                   row.get('created_at'), version=row.get('number'), runtime_platform=row.get('platform'), sha256=row.get('sha'))
             for row in rows[:limit]]
    return source, items


def _packagist(resource, limit, get):
    source = f'https://repo.packagist.org/p2/{quote(resource, safe="/")}.json'
    data = _json(get, source)
    rows = _rows((data.get('packages') or {}).get(resource))
    if data.get('minified') not in (None, 'composer/2.0'):
        raise ValueError('Unknown Packagist metadata compression format')
    items, previous = [], {}
    for delta in rows[:limit]:
        row = dict(previous) if data.get('minified') else {}
        for key, value in delta.items():
            if value == '__unset':
                row.pop(key, None)
            else:
                row[key] = value
        previous = row
        if row.get('name') != resource or not row.get('version'):
            raise ValueError('Packagist package identity or version missing')
        version = row['version']
        items.append(_item(resource + '@' + version, f'https://packagist.org/packages/{quote(resource, safe="/")}#{quote(version, safe="")}',
                           f'{resource} {version}', row.get('description'), row.get('authors'), row.get('time'),
                           version=version, source_reference=(row.get('source') or {}).get('reference')))
    return source, items


def _nuget(resource, limit, get):
    # This documented non-gzipped resource is the SemVer1-compatible view;
    # packages marked SemVer2-only are outside this adapter's stated scope.
    source = f'https://api.nuget.org/v3/registration5-semver1/{quote(resource.lower(), safe="")}/index.json'
    data = _json(get, source)
    pages = _rows(data, 'items')
    items = []
    for page in reversed(pages):
        if len(items) >= limit:
            break
        if 'items' not in page:
            page_url = page.get('@id') or ''
            parsed = urlsplit(page_url)
            if parsed.scheme != 'https' or parsed.netloc != 'api.nuget.org' or not parsed.path.startswith('/v3/registration'):
                raise ValueError('Unexpected NuGet registration page URL')
            page = _json(get, page_url)
        for entry in reversed(_rows(page, 'items')):
            row = entry.get('catalogEntry')
            if not isinstance(row, dict) or str(row.get('id') or '').lower() != resource.lower() or not row.get('version'):
                raise ValueError('NuGet package identity or version missing')
            version = row['version']
            items.append(_item(resource.lower() + '@' + version,
                               f'https://www.nuget.org/packages/{quote(resource, safe="")}/{quote(version, safe="")}',
                               f'{row["id"]} {version}', row.get('description'), row.get('authors'), row.get('published'),
                               version=version, listed=row.get('listed')))
            if len(items) >= limit:
                break
    return source, items


def fetch(platform, url, limit, get):
    if platform not in PLATFORMS:
        raise ValueError('Unknown code platform')
    if limit < 1:
        raise ValueError('Limit must be positive')
    resource, kind = _target(platform, url)
    limit = min(limit, 100)
    if platform not in _REGISTRIES:
        source, items = _commits(platform, resource, kind, limit, get)
    else:
        source, items = {'npm': _npm, 'pypi': _pypi, 'cratesio': _cratesio,
                         'rubygems': _rubygems, 'packagist': _packagist, 'nuget': _nuget}[platform](resource, limit, get)
    if not items or any(not item.get('id') or not item.get('url') or not (item.get('title') or item.get('text')) for item in items):
        raise ValueError('API returned no usable public items')
    if platform in _REGISTRIES and any(not item.get('version') for item in items):
        raise ValueError('API returned a release without a version')
    for item in items:
        parsed = urlsplit(item['url'])
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('API returned an unsafe item URL')
    text = '\n\n'.join(item['title'] + '\n' + item['text'] for item in items)
    return {'platform': platform, 'family': 'code',
            'type': 'package_releases' if platform in _REGISTRIES else 'repository_commits',
            'url': url, 'source_url': source, 'items': items, 'total_items': len(items),
            'title': resource, 'text': text, 'content': text,
            'extraction_status': 'public_api', 'coverage': PLATFORMS[platform]['coverage']}
