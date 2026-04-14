#!/usr/bin/env python3
"""
analytics/ingest_pushshift.py

Downloads Pushshift Reddit submission shards from HuggingFace and filters
to an expanded set of ~50 internet-culture subreddits for post performance
prediction training. Each monthly shard is ~1.5 GB of raw data.

Key design choices:
  - Covers full 2016–2018 history (all 36 monthly shards) — most target subs
    didn't exist before 2016, so earlier data yields near zero
  - Keeps top-N by score per subreddit (not first-N encountered) — the 50k
    posts we keep are the genuinely best-performing ones
  - Includes selftext (post body) for text posts
  - Pure pandas — no Spark write issues on Windows
  - Combine with ingest_reddit.py (--merge-reddit) for 2019+ coverage

Output: data/parquet/corpus_extended/part-00000.parquet

Usage:
  python analytics/ingest_pushshift.py                  # all 36 shards (2016–2018)
  python analytics/ingest_pushshift.py --list           # list shards + cache status
  python analytics/ingest_pushshift.py --skip-download  # use cached files only
  python analytics/ingest_pushshift.py --max-per-sub 30000
  python analytics/ingest_pushshift.py --merge-reddit   # merge with Reddit API data
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

# ── Subreddit list ────────────────────────────────────────────────────────────
# Core 28 UNIT-7 subs + related internet-culture subs for predictor coverage.
# Grouped by aesthetic so it's easy to audit.

SUBREDDITS = {s.lower() for s in [
    # UNIT-7 core — surreal / cursed / liminal
    'okbuddyretard', 'shitposting', 'imsorryjon',
    'cursedmemes', 'hmmm', 'surrealmemes',
    'deepfriedmemes', 'sbubby', 'nukedmemes',
    'angryupvote', 'meirl', 'me_irl',
    'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
    'deadmalls', 'thomasthetankengine', 'OSHA',
    'CrappyDesign', 'cursedcomics', 'cursedcomments',
    'analog_horror', '19684', 'backrooms',
    'oddlyterrifying', 'SCP', 'weirdcore', 'forbiddensnacks',

    # High-volume meme subs — predictor training signal
    'funny', 'memes', 'dankmemes', 'AdviceAnimals',
    'me_irl', '2meirl4meirl', 'Meirl',

    # Absurdist / internet humor
    '4chan', 'greentext', 'copypasta', 'comedyheaven',
    'fellowkids', 'woof_irl', 'birdsarentreal',
    'whywouldyoudothat', 'unexpected',

    # Horror-adjacent (fits UNIT-7 aesthetic)
    'nosleep', 'creepy', 'creepypasta', 'glitch_in_the_matrix',
    'Thetruthishere', 'UnresolvedMysteries',

    # Cringe / fail / observation humor
    'facepalm', 'KidsAreFuckingStupid', 'Whatcouldgowrong',
    'technicallythetruth', 'Showerthoughts',
    'mildlyinfuriating', 'mildlyinteresting',

    # Visual oddity
    'misleadingthumbnails', 'confusing_perspective',
    'AccidentalRenaissance', 'photoshopbattles',
]}

SCORE_THRESHOLD = 5
MAX_PER_SUB     = 50_000   # hard cap per subreddit — keeps dataset balanced
DEFAULT_OUT     = 'data/parquet/corpus_extended'
CACHE_DIR       = Path('data/pushshift_cache')

HF_BASE = 'https://huggingface.co/datasets/fddemarco/pushshift-reddit/resolve/main/data'

# All 2016–2018 shards — full historical coverage for our target subs
# Most meme subreddits launched 2016–2017; going earlier yields near zero
# Naming: RS_YYYY-MM_00.parquet (zero-padded shard index)
ALL_SHARDS = [
    'RS_2018-12_00.parquet', 'RS_2018-11_00.parquet', 'RS_2018-10_00.parquet',
    'RS_2018-09_00.parquet', 'RS_2018-08_00.parquet', 'RS_2018-07_00.parquet',
    'RS_2018-06_00.parquet', 'RS_2018-05_00.parquet', 'RS_2018-04_00.parquet',
    'RS_2018-03_00.parquet', 'RS_2018-02_00.parquet', 'RS_2018-01_00.parquet',
    'RS_2017-12_00.parquet', 'RS_2017-11_00.parquet', 'RS_2017-10_00.parquet',
    'RS_2017-09_00.parquet', 'RS_2017-08_00.parquet', 'RS_2017-07_00.parquet',
    'RS_2017-06_00.parquet', 'RS_2017-05_00.parquet', 'RS_2017-04_00.parquet',
    'RS_2017-03_00.parquet', 'RS_2017-02_00.parquet', 'RS_2017-01_00.parquet',
    'RS_2016-12_00.parquet', 'RS_2016-11_00.parquet', 'RS_2016-10_00.parquet',
    'RS_2016-09_00.parquet', 'RS_2016-08_00.parquet', 'RS_2016-07_00.parquet',
    'RS_2016-06_00.parquet', 'RS_2016-05_00.parquet', 'RS_2016-04_00.parquet',
    'RS_2016-03_00.parquet', 'RS_2016-02_00.parquet', 'RS_2016-01_00.parquet',
]

# Columns to keep — selftext is the key one for file size
KEEP_COLS = ['id', 'subreddit', 'title', 'selftext', 'score',
             'num_comments', 'created_utc', 'domain', 'url']


# ── Download ──────────────────────────────────────────────────────────────────

def download_shard(shard_name: str, cache_dir: Path) -> Path | None:
    dest = cache_dir / shard_name
    if dest.exists():
        print(f'  cached: {shard_name} ({dest.stat().st_size / 1e9:.2f} GB)')
        return dest

    url = f'{HF_BASE}/{shard_name}'
    print(f'  downloading: {url}')
    cache_dir.mkdir(parents=True, exist_ok=True)

    try:
        r = requests.get(url, stream=True, timeout=60,
                         headers={'User-Agent': 'unit7-ingest/0.1'})
        r.raise_for_status()
        total      = int(r.headers.get('content-length', 0))
        downloaded = 0
        start      = time.time()

        with open(dest, 'wb') as f:
            for chunk in r.iter_content(chunk_size=8 * 1024 * 1024):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct   = downloaded / total * 100
                    mb    = downloaded / 1e6
                    speed = downloaded / (time.time() - start) / 1e6
                    print(f'\r    {pct:5.1f}%  {mb:.0f}/{total/1e6:.0f} MB  {speed:.1f} MB/s   ',
                          end='', flush=True)
        print()
        print(f'  saved: {dest} ({dest.stat().st_size / 1e9:.2f} GB)')
        return dest
    except Exception as e:
        print(f'  error downloading {shard_name}: {e}')
        if dest.exists():
            dest.unlink()
        return None


# ── Filter ────────────────────────────────────────────────────────────────────

def filter_shard(path: Path) -> pd.DataFrame:
    """
    Read one shard, apply basic filters (subreddit, score, title).
    No per-sub cap here — we collect everything, then rank by score at the end.
    """
    print(f'  reading {path.name} ({path.stat().st_size / 1e9:.2f} GB)...')

    try:
        df = pd.read_parquet(path, columns=KEEP_COLS)
    except Exception:
        df = pd.read_parquet(path)
        for col in KEEP_COLS:
            if col not in df.columns:
                df[col] = None

    total_in_shard = len(df)

    # Basic filters
    df['subreddit'] = df['subreddit'].str.lower().fillna('')
    df = df[df['subreddit'].isin(SUBREDDITS)]
    df = df[df['score'].fillna(0) >= SCORE_THRESHOLD]
    df = df[df['title'].notna() & (df['title'].str.strip() != '')]

    # Clean selftext
    df['selftext'] = df['selftext'].fillna('')
    df.loc[df['selftext'].isin(['[removed]', '[deleted]']), 'selftext'] = ''

    # Normalize types
    df['id']           = df['id'].astype(str)
    df['title']        = df['title'].str.strip()
    df['score']        = df['score'].fillna(0).astype(float)
    df['num_comments'] = df['num_comments'].fillna(0).astype(int)
    df['created_utc']  = df['created_utc'].fillna(0).astype(int)
    df['domain']       = df['domain'].fillna('').astype(str)
    df['url']          = df['url'].fillna('').astype(str)

    kept = len(df)
    print(f'    {total_in_shard:,} rows → {kept:,} matched target subs')
    return df[KEEP_COLS]


def apply_top_n_per_sub(df: pd.DataFrame, max_per_sub: int) -> pd.DataFrame:
    """
    Keep the top-N posts by score per subreddit.
    Call this once after all shards are collected + deduplicated.
    """
    return (
        df.sort_values('score', ascending=False)
          .groupby('subreddit', group_keys=False)
          .head(max_per_sub)
          .reset_index(drop=True)
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def list_shards():
    print(f'All shards (2016–2018), {len(ALL_SHARDS)} total:')
    for s in ALL_SHARDS:
        cached = '✓' if (CACHE_DIR / s).exists() else ' '
        size   = f'  {(CACHE_DIR / s).stat().st_size / 1e9:.2f} GB' if (CACHE_DIR / s).exists() else ''
        print(f'  [{cached}] {s}{size}')


def main():
    parser = argparse.ArgumentParser(description='Ingest Pushshift Reddit data for UNIT-7')
    parser.add_argument('--out',           default=DEFAULT_OUT,
                        help=f'Output parquet dir (default: {DEFAULT_OUT})')
    parser.add_argument('--cache-dir',     default=str(CACHE_DIR))
    parser.add_argument('--max-per-sub',   type=int,  default=MAX_PER_SUB,
                        help=f'Top-N posts kept per subreddit by score (default: {MAX_PER_SUB})')
    parser.add_argument('--skip-download', action='store_true',
                        help='Use only already-cached shards, skip downloading')
    parser.add_argument('--merge-reddit',  action='store_true',
                        help='Merge with existing corpus_extended (Reddit API data)')
    parser.add_argument('--list',          action='store_true',
                        help='List all shards and cache status, then exit')
    args = parser.parse_args()

    if args.list:
        list_shards()
        return

    cache_dir = Path(args.cache_dir)
    targets   = ALL_SHARDS

    # Download phase
    if args.skip_download:
        shards_to_use = sorted(cache_dir.rglob('*.parquet'))
        if not shards_to_use:
            print(f'No cached shards found in {cache_dir}')
            sys.exit(1)
        print(f'Using {len(shards_to_use)} cached shards (skip-download mode)')
    else:
        raw_gb = len(targets) * 1.5
        print(f'Pushshift ingest — full 2016–2018 history ({len(targets)} shards, ~{raw_gb:.0f} GB raw)')
        print(f'Target subreddits : {len(SUBREDDITS)}')
        print(f'Top-N per sub     : {args.max_per_sub:,} (ranked by score)')
        print(f'Output            : {args.out}')
        print()

        shards_to_use = []
        for i, name in enumerate(targets, 1):
            print(f'[{i}/{len(targets)}] {name}')
            path = download_shard(name, cache_dir)
            if path:
                shards_to_use.append(path)
        print()

    if not shards_to_use:
        print('No shards to process.')
        sys.exit(1)

    # Filter phase — collect everything, no per-sub cap yet
    print('Filtering shards...')
    frames = []
    for path in shards_to_use:
        df = filter_shard(path)
        if not df.empty:
            frames.append(df)

    if not frames:
        print('No posts collected.')
        sys.exit(1)

    # Deduplicate, then keep top-N per sub by score
    print('\nDeduplicating and ranking...')
    merged = pd.concat(frames, ignore_index=True).drop_duplicates(subset='id')
    print(f'  {len(merged):,} unique posts across all shards')
    merged = apply_top_n_per_sub(merged, args.max_per_sub)
    print(f'  {len(merged):,} after top-{args.max_per_sub:,}-by-score per subreddit')

    # Optionally merge with existing Reddit API corpus
    if args.merge_reddit:
        reddit_path = Path(args.out) / 'part-00000.parquet'
        if reddit_path.exists():
            print(f'\nMerging with Reddit API data: {reddit_path}')
            reddit_df = pd.read_parquet(reddit_path)
            # Add missing columns
            for col in KEEP_COLS:
                if col not in reddit_df.columns:
                    reddit_df[col] = ''
            before = len(merged)
            merged = pd.concat([merged, reddit_df], ignore_index=True).drop_duplicates(subset='id')
            print(f'  Reddit: {len(reddit_df):,} posts → merged total: {len(merged):,}')

    merged = merged.reset_index(drop=True)
    total  = len(merged)

    # Write
    out_dir  = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'part-00000.parquet'
    merged.to_parquet(str(out_file), index=False, compression=None)
    size_gb = out_file.stat().st_size / 1e9

    print(f'\n── Results ──────────────────────────────────────')
    print(f'Posts total    : {total:,}')
    print(f'Output size    : {size_gb:.2f} GB')
    print(f'Output path    : {out_file}')

    # Per-subreddit breakdown
    print(f'\nPer-subreddit breakdown:')
    breakdown = merged.groupby('subreddit').agg(
        posts=('id', 'count'),
        avg_score=('score', 'mean'),
        with_body=('selftext', lambda x: (x.str.len() > 10).sum()),
    ).sort_values('posts', ascending=False)
    breakdown['avg_score'] = breakdown['avg_score'].round(1)
    print(breakdown.to_string())

    counts = merged.groupby('subreddit')['id'].count()
    at_cap = counts[counts >= args.max_per_sub].index.tolist()
    if at_cap:
        print(f'\n{len(at_cap)} subreddits hit the {args.max_per_sub:,} cap:')
        print('  ' + ', '.join(sorted(at_cap)))

    low = counts[counts < 1000]
    if not low.empty:
        print(f'\nLow yield (<1000 posts) — consider more shards:')
        for sub, count in low.sort_values().items():
            print(f'  r/{sub}: {count}')

    print(f'\nNext: python analytics/build_corpus.py --merge-extended')


if __name__ == '__main__':
    main()
