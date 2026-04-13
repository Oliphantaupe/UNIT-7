#!/usr/bin/env python3
"""
analytics/ingest_reddit.py

Scrapes all 28 subreddits via Reddit public JSON API to build a balanced,
recent corpus for post performance scoring.

No auth, no PRAW. Hits top/all, top/year, top/month, top/week, hot —
up to 1000 posts per listing (Reddit's hard cap). No media filter —
captures all posts since we only need title + score.

Expected output: ~3000-5000 posts per subreddit, ~100k total.
Runtime: ~15-20 minutes.

Usage:
  python analytics/ingest_reddit.py
  python analytics/ingest_reddit.py --subreddit me_irl   # test single sub
  python analytics/ingest_reddit.py --out data/parquet/corpus_extended
"""

import argparse
import sys
import time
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

# Each tuple: (sort, time_filter, max_pages)
# Reddit hard cap: 1000 posts per listing = 10 pages of 100
LISTING_PLAN = [
    ('top', 'all',   10),
    ('top', 'year',  10),
    ('top', 'month', 10),
    ('top', 'week',  10),
    ('hot', None,    10),
]

SCORE_THRESHOLD = 5
RATE_SLEEP      = 2.0
REQUEST_TIMEOUT = 12
HEADERS         = {'User-Agent': 'unit7-corpus/0.1'}
RETRY_BACKOFF   = [60, 120, 240]

DEFAULT_OUT = 'data/parquet/corpus_extended'


# ── Fetch ─────────────────────────────────────────────────────────────────────

def fetch_page(subreddit, sort, time_filter=None, after=None):
    params = {'limit': 100, 'raw_json': 1}
    if time_filter:
        params['t'] = time_filter
    if after:
        params['after'] = after

    url = f'https://www.reddit.com/r/{subreddit}/{sort}.json'
    for attempt, backoff in enumerate([0] + RETRY_BACKOFF):
        if backoff:
            print(f'    rate limited — waiting {backoff}s')
            time.sleep(backoff)
        try:
            r = requests.get(url, headers=HEADERS, params=params, timeout=REQUEST_TIMEOUT)
            if r.status_code == 429:
                continue
            if r.status_code == 404:
                return [], None
            r.raise_for_status()
            data = r.json()['data']
            posts = [c['data'] for c in data['children']]
            return posts, data.get('after')
        except Exception as e:
            if attempt < len(RETRY_BACKOFF):
                continue
            print(f'    fetch error: {e}')
    return [], None


def scrape_subreddit(subreddit):
    seen      = set()
    collected = []

    for sort, time_filter, max_pages in LISTING_PLAN:
        after = None
        label = f'{sort}/{time_filter}' if time_filter else sort

        for page_num in range(1, max_pages + 1):
            posts, after = fetch_page(subreddit, sort, time_filter, after)
            time.sleep(RATE_SLEEP)

            new = 0
            for p in posts:
                pid = p.get('id', '')
                if not pid or pid in seen:
                    continue
                if p.get('score', 0) < SCORE_THRESHOLD:
                    continue
                if p.get('over_18'):
                    continue
                title = p.get('title', '').strip()
                if not title:
                    continue

                seen.add(pid)
                collected.append({
                    'id':           pid,
                    'subreddit':    subreddit.lower(),
                    'title':        title,
                    'score':        float(p.get('score', 0)),
                    'num_comments': int(p.get('num_comments', 0)),
                    'created_utc':  int(p.get('created_utc', 0)),
                })
                new += 1

            if new > 0:
                print(f'    {label} p{page_num}: +{new} (total: {len(collected)})')
            if not after:
                break

    return collected


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out',        default=DEFAULT_OUT)
    parser.add_argument('--subreddit',  default=None)
    args = parser.parse_args()

    targets = [args.subreddit] if args.subreddit else SUBREDDITS

    print(f'Reddit corpus scraper')
    print(f'Subreddits : {len(targets)}')
    print(f'Output     : {args.out}')
    print()

    all_rows = []
    for i, sub in enumerate(targets, 1):
        print(f'[{i}/{len(targets)}] r/{sub}')
        rows = scrape_subreddit(sub)
        all_rows.extend(rows)
        print(f'  {len(rows):,} posts\n')

    if not all_rows:
        print('No posts collected.')
        sys.exit(1)

    df = pd.DataFrame(all_rows).drop_duplicates(subset='id').reset_index(drop=True)
    total = len(df)

    print(f'Total: {total:,} posts across {df["subreddit"].nunique()} subreddits')
    print()

    breakdown = df.groupby('subreddit').agg(
        posts=('id', 'count'),
        avg_score=('score', 'mean'),
    ).sort_values('posts', ascending=False)
    breakdown['avg_score'] = breakdown['avg_score'].round(1)
    print(breakdown.to_string())

    out_dir  = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'part-00000.parquet'
    df.to_parquet(str(out_file), index=False)
    print(f'\nWritten: {out_file}')


if __name__ == '__main__':
    main()
