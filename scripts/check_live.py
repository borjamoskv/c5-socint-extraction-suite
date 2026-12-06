#!/usr/bin/env python3
"""Opt-in, bounded real-service checks. Never run this script in offline CI."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint.core import verify_merkle_seal
from socint import catalog

ROOT = Path(__file__).resolve().parents[1]


SUCCESS_STATUSES = ('passed', 'metadata_only', 'directory_only')


def assess(platform, data, limit=None):
    if not verify_merkle_seal(data):
        raise ValueError('Returned evidence does not verify')
    expected = platform if platform != 'prediction' else ('polymarket', 'manifold')
    if data.get('platform') not in ((expected,) if isinstance(expected, str) else expected):
        raise ValueError('Returned platform does not match the requested adapter')
    if platform in catalog.definitions():
        catalog.validate_capture(platform, data, limit)
        if data.get('type') in ('room_directory', 'directory') or data.get('extraction_status') == 'directory_only':
            return 'directory_only'
        if data.get('extraction_status') == 'metadata_only':
            return 'metadata_only'
        return 'passed'
    if platform == 'youtube':
        if not data.get('title') or not data.get('author') or data.get('transcript'):
            raise ValueError('Expected real oEmbed metadata without fabricated captions')
        return 'metadata_only'
    collection = {'substack': 'posts', 'reddit': 'posts', 'telegram': 'messages',
                  'github': 'commits', 'wikipedia': 'revisions'}.get(platform)
    if collection and not data.get(collection):
        raise ValueError(f'No {collection} returned')
    if platform in ('x', 'bluesky') and not (data.get('screen_name') or data.get('handle')):
        raise ValueError('No profile identifier returned')
    if platform == 'hackernews' and not data.get('id'):
        raise ValueError('No item identifier returned')
    if platform == 'mastodon' and not data.get('content'):
        raise ValueError('No status content returned')
    if platform == 'prediction' and not data.get('title'):
        raise ValueError('No market title returned')
    return 'passed'


def failure_status(diagnostic):
    message = diagnostic.lower()
    if 'credentials_required:' in message or 'reddit_access_token' in message:
        return 'credentials_required'
    if 'http 429' in message:
        return 'rate_limited'
    return 'failed'


def assert_target(target, data):
    if data.get('url', '').rstrip('/') != target['url'].rstrip('/'):
        raise ValueError('Capture target does not match the requested URL')
    if 'expected_ids' in target:
        items = data.get('items')
        if not isinstance(items, list) or [item.get('id') for item in items] != target['expected_ids']:
            raise ValueError('Capture records do not match expected_ids exactly')


def reused_capture(path, target, limit, max_age):
    """Reuse a sealed live receipt with its original timestamp, never a new probe."""
    data = json.loads(path.read_text(encoding='utf-8'))
    status = assess(target['platform'], data, limit)
    assert_target(target, data)
    captured_at = data.get('captured_at') or data.get('extracted_at')
    if not isinstance(captured_at, str) or not captured_at:
        raise ValueError('Reused capture does not contain its original capture time')
    timestamp = datetime.fromisoformat(captured_at.replace('Z', '+00:00'))
    if timestamp.tzinfo is None:
        raise ValueError('Reused capture time must include a timezone')
    age = (datetime.now(timezone.utc) - timestamp).total_seconds()
    if age < -60 or age > max_age:
        raise ValueError('Reused capture is outside the allowed age window')
    return data, status, captured_at


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True, help='Explicitly enable outbound requests')
    parser.add_argument('--targets', type=Path, required=True, help='JSON array of {name, platform, url}')
    parser.add_argument('--output-dir', type=Path, required=True, help='New directory for captured JSON and summary')
    parser.add_argument('--timeout', type=float, default=90)
    parser.add_argument('--limit', type=int, default=3)
    parser.add_argument('--only', help='Comma-separated platform selectors, target names or family names')
    parser.add_argument('--reuse', action='append', default=[], metavar='NAME=JSON_FILE',
                        help='Reuse a recent verified capture for this named target; makes no request for that target')
    parser.add_argument('--reuse-max-age', type=float, default=3600,
                        help='Maximum reused capture age in seconds; original capture time is retained')
    args = parser.parse_args()
    targets = json.loads(args.targets.read_text(encoding='utf-8'))
    if not isinstance(targets, list) or not targets or not math.isfinite(args.timeout) or args.timeout <= 0 or args.limit < 1:
        parser.error('Targets must be a nonempty list and timeout/limit positive')
    if not math.isfinite(args.reuse_max_age) or args.reuse_max_age <= 0:
        parser.error('--reuse-max-age must be positive')
    if any(not isinstance(target, dict) or not all(isinstance(target.get(key), str) and target[key]
           for key in ('name', 'platform', 'url')) for target in targets):
        parser.error('Each target needs nonempty name, platform and URL strings')
    if len({target['name'] for target in targets}) != len(targets):
        parser.error('Target names must be unique')
    for target in targets:
        if 'expected_ids' in target:
            ids = target['expected_ids']
            if (not isinstance(ids, list) or not ids or len(ids) > args.limit
                    or any(not isinstance(value, str) or not value for value in ids)
                    or len(set(ids)) != len(ids)):
                parser.error('expected_ids must be a nonempty list of unique strings within --limit')
    try:
        for target in targets:
            # Validate before serializing a row: even rejected inputs must not
            # copy embedded credentials into the live-check summary.
            catalog.validate_target(target['url'])
    except ValueError as exc:
        parser.error(str(exc))
    if args.only:
        selected = set(args.only.split(','))
        known = {value for target in targets for value in (target['name'], target['platform'], target.get('family'))}
        if not selected <= known:
            parser.error('--only contains unknown target names, platforms or families')
        targets = [target for target in targets if selected.intersection((target['name'], target['platform'], target.get('family')))]
    reuse = {}
    for specification in args.reuse:
        name, separator, path = specification.partition('=')
        if not separator or not path or name in reuse or name not in {target['name'] for target in targets}:
            parser.error('--reuse requires a unique selected target name and JSON path')
        reuse[name] = Path(path)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    results = []
    for index, target in enumerate(targets):
        started = time.monotonic()
        report = args.output_dir / f'{index:02d}.json'
        row = dict(target, checked_at=datetime.now(timezone.utc).isoformat())
        command = [sys.executable, str(ROOT / 'bin/socint'), '--platform', target['platform'],
                   '--url', target['url'], '--format', 'json', '--limit', str(args.limit), '--depth', '1',
                   '--output', str(report)]
        try:
            if target['name'] in reuse:
                data, row['status'], row['captured_at'] = reused_capture(
                    reuse[target['name']], target, args.limit, args.reuse_max_age)
                report.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
                row.update(evidence_origin='reused_capture', exit_code=0,
                           diagnostic='Reused verified capture; no request made for this target.')
            else:
                process = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout)
                row.update(exit_code=process.returncode, diagnostic=process.stderr.strip(), evidence_origin='live_cli')
                if process.returncode:
                    row['status'] = failure_status(process.stderr)
                else:
                    data = json.loads(report.read_text(encoding='utf-8'))
                    row['status'] = assess(target['platform'], data, args.limit)
                    assert_target(target, data)
                    row['captured_at'] = data.get('captured_at') or data.get('extracted_at')
            if row['status'] in SUCCESS_STATUSES:
                row['evidence_file'] = report.name
                row['merkle_root'] = data['merkle_seal']['merkle_root']
                row['counts'] = {key: len(value) for key, value in data.items() if isinstance(value, list)}
                row['extraction_status'] = data.get('extraction_status')
                row['coverage'] = data.get('coverage')
        except (OSError, ValueError, TypeError, subprocess.TimeoutExpired) as exc:
            row.update(status='failed', diagnostic=str(exc))
        row['seconds'] = round(time.monotonic() - started, 3)
        results.append(row)
        print(f"{row['name']}: {row['status']}", flush=True)
        summary = {'checked_at': datetime.now(timezone.utc).isoformat(), 'results': results}
        (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    return 0 if all(row['status'] in SUCCESS_STATUSES for row in results) else 1


if __name__ == '__main__':
    sys.exit(main())
