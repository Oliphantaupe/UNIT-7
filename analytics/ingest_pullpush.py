#!/usr/bin/env python3
"""
analytics/ingest_pullpush.py

Builds a balanced, recent corpus from PullPush (Pushshift successor).
Queries each of the 28 target subreddits via the PullPush API, collecting
recent high-scoring posts (2020–present), capped per subreddit for balance.

Why PullPush over Pushshift:
  - Active, free, no auth required
  - Covers 2020-present (recent data)
  - Per-subreddit queries — no need to scan full archive

Strategy:
  - Paginate newest-first using `before` timestamp cursor
  - Filter score >= SCORE_THRESHOLD
  - Stop at MAX_PER_SUB posts or MIN_DATE, whichever comes first
  - Sort collected posts by score desc, keep top MAX_PER_SUB

Output:
  data/parquet/corpus_extended/part-00000.parquet   (replaces Pushshift data)

Usage:
  python analytics/ingest_pullpush.py
  python analytics/ingest_pullpush.py --max-per-sub 10000
  python analytics/ingest_pullpush.py --subreddit me_irl   # test single sub
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

# ── Config ────────────────────────────────────────────────────────────────────

SUBREDDITS = [
    'okbuddyretard', 'shitposting', 'imsorryjon',
    'cursedmemes', 'hmmm', 'surrealmemes',
    'deepfriedmemes', 'sbubby', 'nukedmemes',
    'angryupvote', 'meirl', 'me_irl',
    'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
    'deadmalls', 'thomasthetankengine', 'OSHA',
    'CrappyDesign', 'cursedcomics', 'cursedcomments',
    'analog_horror', '19684', 'backrooms',
    'oddlyterrifying', 'SCP', 'weirdcore', 'forbiddensnacks',
]

SCORE_THRESHOLD = 10
MAX_PER_SUB     = 20_000
MIN_DATE        = int(datetime(2019, 1, 1).timestamp())   # don't go older than 2019
PAGE_SIZE       = 100
RATE_SLEEP      = 1.0   # seconds between requests
RETRY_BACKOFF   = [10, 30, 60]

API_URL  = 'https://api.pullpush.io/reddit/search/submission'
HEADERS  = {'User-Agent': 'unit7-corpus/0.1'}

DEFAULT_OUT = 'data/parquet/corpus_extended'


# ── Fetch ─────────────────────────────────────────────────────────────────────

def fetch_page(subreddit: str, before: int) -> list[dict]:
    params = {
        'subreddit': subreddit,
        'limit':     PAGE_SIZE,
        'before':    before,
        'sort_type': 'created_utc',
        'sort':      'desc',
    }
    for attempt, backoff in enumerate([0] + RETRY_BACKOFF):
        if backoff:
            print(f'    retrying in {backoff}s...')
            time.sleep(backoff)
        try:
            r = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
            if r.status_code == 429:
                continue
            r.raise_for_status()
            return r.json().get('data', [])
        except Exception as e:
            if attempt < len(RETRY_BACKOFF):
                continue
            print(f'    fetch error: {e}')
    return []


def scrape_subreddit(subreddit: str, max_posts: int) -> list[dict]:
    collected = []
    seen_ids  = set()
    before    = int(datetime.now().timestamp())
    page      = 0

    while len(collected) < max_posts:
        posts = fetch_page(subreddit, before)
        time.sleep(RATE_SLEEP)
        page += 1

        if not posts:
            break

        new = 0
        oldest_ts = before
        for p in posts:
            ts = int(p.get('created_utc', 0))
            oldest_ts = min(oldest_ts, ts)

            pid = p.get('id', '')
            if pid in seen_ids:
                continue
            seen_ids.add(pid)

            if p.get('score', 0) < SCORE_THRESHOLD:
                continue
            if not p.get('title', '').strip():
                continue

            collected.append({
                'id':          pid,
                'subreddit':   subreddit.lower(),
                'title':       p['title'].strip(),
                'score':       float(p.get('score', 0)),
                'num_comments': int(p.get('num_comments', 0)),
                'created_utc': ts,
            })
            new += 1

        if new > 0 or page % 10 == 0:
            print(f'    page {page}: +{new} (total: {len(collected)}, oldest: {datetime.utcfromtimestamp(oldest_ts).strftime("%Y-%m")})')

        # Stop if we've gone past MIN_DATE
        if oldest_ts <= MIN_DATE:
            print(f'    reached min date ({datetime.utcfromtimestamp(MIN_DATE).strftime("%Y-%m-%d")}), stopping')
            break

        before = oldest_ts

    # Sort by score, take top N
    collected.sort(key=lambda x: x['score'], reverse=True)
    return collected[:max_posts]


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Build balanced corpus from PullPush API')
    parser.add_argument('--out',          default=DEFAULT_OUT)
    parser.add_argument('--max-per-sub',  type=int, default=MAX_PER_SUB,
                        help=f'Max posts per subreddit (default: {MAX_PER_SUB})')
    parser.add_argument('--subreddit',    default=None, help='Single subreddit (for testing)')
    args = parser.parse_args()

    targets = [args.subreddit] if args.subreddit else SUBREDDITS

    print(f'PullPush corpus builder')
    print(f'Subreddits  : {len(targets)}')
    print(f'Max/sub     : {args.max_per_sub:,}')
    print(f'Min date    : {datetime.utcfromtimestamp(MIN_DATE).strftime("%Y-%m-%d")}')
    print(f'Output      : {args.out}')
    print()

    all_rows = []
    for i, sub in enumerate(targets, 1):
        print(f'[{i}/{len(targets)}] r/{sub}')
        rows = scrape_subreddit(sub, args.max_per_sub)
        all_rows.extend(rows)
        print(f'  collected {len(rows):,} posts\n')

    if not all_rows:
        print('No posts collected.')
        sys.exit(1)

    df = pd.DataFrame(all_rows).drop_duplicates(subset='id').reset_index(drop=True)
    total = len(df)
    print(f'Total: {total:,} posts across {df["subreddit"].nunique()} subreddits')

    print('\nPer-subreddit breakdown:')
    breakdown = df.groupby('subreddit').agg(
        posts=('id', 'count'),
        avg_score=('score', 'mean'),
        max_score=('score', 'max'),
    ).sort_values('posts', ascending=False)
    breakdown['avg_score'] = breakdown['avg_score'].round(1)
    print(breakdown.to_string())

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'part-00000.parquet'
    df.to_parquet(str(out_file), index=False)
    print(f'\nWritten to {out_file}')


if __name__ == '__main__':
    main()
