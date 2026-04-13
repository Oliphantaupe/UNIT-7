#!/usr/bin/env python3
"""
analytics/build_corpus.py

Scrapes posts from all 28 subreddits to build UNIT-7's training corpus.
Uses Reddit public JSON API only — no auth required.

Strategy:
  - Pulls from top (all-time), top (year), top (month), hot for each subreddit
  - Hard cap per subreddit (default 3000) to keep distribution balanced
  - Smaller subreddits naturally hit fewer posts — that's expected
  - Deduplicates by post ID across all listing types

Output:
  data/parquet/corpus.parquet     — full corpus for analytics + fine-tuning
  db/unit7.db                     — corpus table for bot runtime RAG

Usage:
  python analytics/build_corpus.py              # full run from scratch
  python analytics/build_corpus.py --resume     # skip subreddits already in DB
  python analytics/build_corpus.py --subreddit cursedmemes   # single sub
  python analytics/build_corpus.py --max-per-sub 2000
"""

import argparse
import os
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, LongType, DoubleType
)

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

BLOCKED_DOMAINS = [
    'alamy.com', 'gettyimages.com', 'shutterstock.com',
    'istockphoto.com', 'dreamstime.com', 'stockphoto.com',
]

SCORE_THRESHOLD = 10
RATE_SLEEP = 2.0
REQUEST_TIMEOUT = 12
HEADERS = {'User-Agent': 'unit7-corpus-builder/0.1'}
RETRY_BACKOFF = [60, 120, 240]

LISTING_PLAN = [
    ('top', 'all',   10),
    ('top', 'year',   5),
    ('top', 'month',  3),
    ('hot', None,     1),
]

DEFAULT_DB = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')
DEFAULT_OUT = 'data/parquet/corpus.parquet'
DEFAULT_MAX = 3000

# ── Reddit fetching ────────────────────────────────────────────────────────────

def fetch_page(subreddit, sort, time_filter=None, after=None):
    params = {'limit': 100, 'raw_json': 1}
    if time_filter:
        params['t'] = time_filter
    if after:
        params['after'] = after

    url = f'https://www.reddit.com/r/{subreddit}/{sort}.json'
    for attempt, backoff in enumerate([0] + RETRY_BACKOFF):
        if backoff:
            print(f'    rate limited — waiting {backoff}s (attempt {attempt + 1}/{len(RETRY_BACKOFF) + 1})')
            time.sleep(backoff)
        try:
            r = requests.get(url, headers=HEADERS, params=params, timeout=REQUEST_TIMEOUT)
            if r.status_code == 429:
                continue
            if r.status_code == 404:
                print(f'    r/{subreddit} not found (404)')
                return [], None
            r.raise_for_status()
            data = r.json()['data']
            posts = [c['data'] for c in data['children']]
            return posts, data.get('after')
        except Exception as e:
            print(f'    fetch error ({sort}/{time_filter}): {e}')
            if attempt < len(RETRY_BACKOFF):
                continue
    return [], None


def is_valid(post):
    if post.get('over_18'):
        return False
    if post.get('score', 0) < SCORE_THRESHOLD:
        return False
    url = post.get('url', '')
    hint = post.get('post_hint', '')
    is_image_url = url.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp'))
    is_image_hint = hint in ('image', 'rich:video')
    is_gallery = post.get('is_gallery', False)
    if not (is_image_url or is_image_hint or is_gallery):
        return False
    if any(d in url for d in BLOCKED_DOMAINS):
        return False
    return True


def scrape_subreddit(subreddit, max_posts):
    seen = set()
    collected = []

    for sort, time_filter, max_pages in LISTING_PLAN:
        if len(collected) >= max_posts:
            break
        label = f'{sort}/{time_filter}' if time_filter else sort
        after = None

        for page_num in range(1, max_pages + 1):
            if len(collected) >= max_posts:
                break
            posts, after = fetch_page(subreddit, sort, time_filter, after)
            time.sleep(RATE_SLEEP)

            new_this_page = 0
            for p in posts:
                pid = p.get('id', '')
                if pid in seen or not is_valid(p):
                    continue
                seen.add(pid)
                collected.append({
                    'id': pid,
                    'subreddit': subreddit.lower(),
                    'title': p.get('title', '').strip(),
                    'url': p.get('url', ''),
                    'upvotes': p.get('score', 0),
                    'comments': p.get('num_comments', 0),
                    'score': p.get('score', 0) + p.get('num_comments', 0) * 2,
                    'created_utc': int(p.get('created_utc', 0)),
                })
                new_this_page += 1

            if new_this_page > 0:
                print(f'    {label} p{page_num}: +{new_this_page} (total: {len(collected)})')
            if not after:
                break

    return collected[:max_posts]


# ── SQLite ─────────────────────────────────────────────────────────────────────

CORPUS_SCHEMA = """
CREATE TABLE IF NOT EXISTS corpus (
    id TEXT PRIMARY KEY,
    subreddit TEXT NOT NULL,
    title TEXT NOT NULL,
    score REAL,
    created_utc INTEGER
);
"""

def init_db(db_path, clean=False):
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else '.', exist_ok=True)
    conn = sqlite3.connect(db_path)
    if clean:
        conn.execute("DROP TABLE IF EXISTS corpus")
    conn.execute(CORPUS_SCHEMA)
    conn.commit()
    return conn


def write_to_db(conn, rows):
    inserted = 0
    for row in rows:
        try:
            conn.execute(
                "INSERT OR IGNORE INTO corpus (id, subreddit, title, score, created_utc) "
                "VALUES (?, ?, ?, ?, ?)",
                (row['id'], row['subreddit'], row['title'], row['score'], row['created_utc'])
            )
            inserted += 1
        except Exception:
            pass
    conn.commit()
    return inserted


def get_db_counts(conn):
    rows = conn.execute(
        "SELECT subreddit, COUNT(*) FROM corpus GROUP BY subreddit"
    ).fetchall()
    return {r[0]: r[1] for r in rows}


# ── Main ───────────────────────────────────────────────────────────────────────

def merge_extended(scraped_out: str, extended_path: str, full_out: str, db_path: str):
    """
    Merge the live-scraped corpus with the Pushshift extended corpus into
    data/parquet/corpus_full/ — the unified big data layer.

    Reads:
      scraped_out    — data/parquet/corpus.parquet  (21k live-scraped posts)
      extended_path  — data/parquet/corpus_extended  (Pushshift posts)
    Writes:
      full_out       — data/parquet/corpus_full     (merged, deduplicated)
      db_path        — SQLite corpus table (replaced with full merged set)
    """
    spark = SparkSession.builder \
        .appName('unit7_corpus_merge') \
        .master('local[*]') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    print(f'Reading scraped corpus   : {scraped_out}')
    scraped = spark.read.parquet(scraped_out).select('id', 'subreddit', 'title', 'score', 'created_utc')

    print(f'Reading extended corpus  : {extended_path}')
    extended = spark.read.parquet(extended_path).select('id', 'subreddit', 'title', 'score', 'created_utc')

    from pyspark.sql import functions as F

    merged = scraped.union(extended).dropDuplicates(['id'])
    total = merged.count()
    print(f'Merged: {total:,} unique posts')

    print(f'\nPer-subreddit breakdown:')
    merged.groupBy('subreddit') \
          .agg(F.count('*').alias('posts'), F.round(F.avg('score'), 1).alias('avg_score')) \
          .orderBy(F.desc('posts')) \
          .show(30, truncate=False)

    # Convert to pandas — Spark write requires winutils on Windows
    print(f'Converting to pandas...')
    pdf = merged.toPandas()
    spark.stop()

    # Write corpus_full with pyarrow (no winutils needed)
    print(f'Writing corpus_full      : {full_out}')
    Path(full_out).mkdir(parents=True, exist_ok=True)
    pdf.to_parquet(str(Path(full_out) / 'part-00000.parquet'), index=False)

    # Update SQLite corpus table
    print(f'Updating SQLite corpus table: {db_path}')
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM corpus")
    conn.executemany(
        "INSERT OR IGNORE INTO corpus (id, subreddit, title, score, created_utc) VALUES (?,?,?,?,?)",
        pdf[['id', 'subreddit', 'title', 'score', 'created_utc']].itertuples(index=False, name=None)
    )
    conn.commit()
    conn.close()

    print(f'\nDone. corpus_full has {total:,} posts.')


def main():
    parser = argparse.ArgumentParser(description='Build UNIT-7 training corpus from Reddit')
    parser.add_argument('--max-per-sub', type=int, default=DEFAULT_MAX,
                        help=f'Max posts per subreddit (default: {DEFAULT_MAX})')
    parser.add_argument('--out', default=DEFAULT_OUT,
                        help=f'Output parquet path (default: {DEFAULT_OUT})')
    parser.add_argument('--db', default=DEFAULT_DB,
                        help=f'SQLite path (default: {DEFAULT_DB})')
    parser.add_argument('--no-db', action='store_true',
                        help='Skip writing to SQLite')
    parser.add_argument('--subreddit', default=None,
                        help='Scrape only this subreddit (for testing)')
    parser.add_argument('--resume', action='store_true',
                        help='Skip subreddits already present in the DB')
    parser.add_argument('--merge-extended', action='store_true',
                        help='Merge corpus_extended/ into corpus_full/ (run after ingest_pushshift.py)')
    parser.add_argument('--extended-path', default='data/parquet/corpus_extended',
                        help='Path to corpus_extended parquet (default: data/parquet/corpus_extended)')
    parser.add_argument('--full-out', default='data/parquet/corpus_full',
                        help='Output path for merged corpus_full (default: data/parquet/corpus_full)')
    args = parser.parse_args()

    if args.merge_extended:
        merge_extended(args.out, args.extended_path, args.full_out, args.db)
        return

    targets = [args.subreddit] if args.subreddit else SUBREDDITS

    # Init DB — clean wipe on full run, keep existing on resume
    conn = None
    if not args.no_db:
        clean = not args.resume and not args.subreddit
        conn = init_db(args.db, clean=clean)

    # Resume: skip subreddits already in DB
    if args.resume and conn:
        existing = set(get_db_counts(conn).keys())
        skipped = [t for t in targets if t.lower() in existing]
        targets = [t for t in targets if t.lower() not in existing]
        if skipped:
            print(f'resuming — skipping {len(skipped)} already collected: {", ".join(skipped)}')

    if not targets:
        print('all subreddits already collected. nothing to do.')
        if conn:
            print_distribution(get_db_counts(conn), args.max_per_sub)
            conn.close()
        return

    print(f'building corpus: {len(targets)} subreddits, cap {args.max_per_sub}/sub')
    print(f'output: {args.out}')
    if conn:
        print(f'db: {args.db}')
    print()

    all_rows = []
    run_stats = {}

    for i, subreddit in enumerate(targets, 1):
        print(f'[{i}/{len(targets)}] r/{subreddit}')
        rows = scrape_subreddit(subreddit, args.max_per_sub)
        all_rows.extend(rows)
        run_stats[subreddit] = len(rows)
        if conn:
            write_to_db(conn, rows)
        print(f'  → {len(rows)} posts collected\n')

    if not all_rows:
        print('no posts collected.')
        if conn:
            conn.close()
        sys.exit(1)

    # Build pandas DataFrame — full DB state if available, else current run
    if conn:
        pdf = pd.read_sql('SELECT * FROM corpus', conn)
    else:
        pdf = pd.DataFrame(all_rows).drop_duplicates(subset='id')

    # Write parquet with Spark
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    schema = StructType([
        StructField('id',          StringType(),  True),
        StructField('subreddit',   StringType(),  True),
        StructField('title',       StringType(),  True),
        StructField('score',       DoubleType(),  True),
        StructField('created_utc', LongType(),    True),
    ])

    spark = SparkSession.builder \
        .appName('unit7_corpus_builder') \
        .master('local[*]') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    df = spark.createDataFrame(pdf[['id', 'subreddit', 'title', 'score', 'created_utc']], schema=schema)
    df.write.mode('overwrite').parquet(str(out_path))
    total = df.count()
    spark.stop()

    print(f'parquet written: {out_path} ({total} rows total)')

    # Distribution — full picture from DB
    if conn:
        print_distribution(get_db_counts(conn), args.max_per_sub)
        conn.close()
    else:
        print_distribution(run_stats, args.max_per_sub)


def print_distribution(counts, max_per_sub):
    total = sum(counts.values())
    print()
    print('── distribution ─────────────────────────────')
    for sub, count in sorted(counts.items(), key=lambda x: x[1], reverse=True):
        bar = '█' * (count * 30 // max_per_sub)
        pct = count / total * 100 if total else 0
        print(f'  {sub:<25} {count:>5}  {pct:4.1f}%  {bar}')
    print(f'  {"TOTAL":<25} {total:>5}')

    low = [(s, c) for s, c in counts.items() if c < 100]
    if low:
        print()
        print('── low yield (< 100 posts) ──────────────────')
        for sub, count in low:
            print(f'  r/{sub}: {count} posts')

    print()
    print('done.')


if __name__ == '__main__':
    main()
