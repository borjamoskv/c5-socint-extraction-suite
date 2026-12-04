#!/usr/bin/env python3
"""Opt-in, bounded real-service checks. Never run this script in offline CI."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint.core import verify_merkle_seal
from socint.feeds import BLOG_PLATFORMS

ROOT = Path(__file__).resolve().parents[1]


def assess(platform, data):
    if not verify_merkle_seal(data):
        raise ValueError('Returned evidence does not verify')
    expected = platform if platform != 'prediction' else ('polymarket', 'manifold')
    if data.get('platform') not in ((expected,) if isinstance(expected, str) else expected):
        raise ValueError('Returned platform does not match the requested adapter')
    if platform == 'youtube':
        if not data.get('title') or not data.get('author') or data.get('transcript'):
            raise ValueError('Expected real oEmbed metadata without fabricated captions')
        return 'metadata_only'
    if platform in BLOG_PLATFORMS and not data.get('posts'):
        raise ValueError('No feed posts returned')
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True, help='Explicitly enable outbound requests')
    parser.add_argument('--targets', type=Path, required=True, help='JSON array of {name, platform, url}')
    parser.add_argument('--output-dir', type=Path, required=True, help='New directory for captured JSON and summary')
    parser.add_argument('--timeout', type=float, default=90)
    args = parser.parse_args()
    targets = json.loads(args.targets.read_text(encoding='utf-8'))
    if not targets or args.timeout <= 0:
        parser.error('Targets must be nonempty and timeout positive')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    results = []
    for index, target in enumerate(targets):
        started = time.monotonic()
        report = args.output_dir / f'{index:02d}.json'
        row = dict(target, checked_at=datetime.now(timezone.utc).isoformat())
        command = [sys.executable, str(ROOT / 'bin/socint'), '--platform', target['platform'],
                   '--url', target['url'], '--format', 'json', '--limit', '3', '--depth', '1',
                   '--output', str(report)]
        try:
            process = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout)
            row['exit_code'] = process.returncode
            row['diagnostic'] = process.stderr.strip()
            if process.returncode:
                row['status'] = 'credentials_required' if 'REDDIT_ACCESS_TOKEN' in process.stderr else 'failed'
            else:
                data = json.loads(report.read_text(encoding='utf-8'))
                row['status'] = assess(target['platform'], data)
                row['evidence_file'] = report.name
                row['merkle_root'] = data['merkle_seal']['merkle_root']
                row['counts'] = {key: len(value) for key, value in data.items() if isinstance(value, list)}
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            row.update(status='failed', diagnostic=str(exc))
        row['seconds'] = round(time.monotonic() - started, 3)
        results.append(row)
        print(f"{row['name']}: {row['status']}", flush=True)
    summary = {'checked_at': datetime.now(timezone.utc).isoformat(), 'results': results}
    (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    return 0 if all(row['status'] in ('passed', 'metadata_only') for row in results) else 1


if __name__ == '__main__':
    sys.exit(main())
