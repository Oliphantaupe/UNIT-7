#!/usr/bin/env python3
"""
analytics/ingest_pushshift.py

Ingests the Pushshift Reddit archive from HuggingFace, filters to the
28 UNIT-7 target subreddits, processes with PySpark, and writes to
data/parquet/corpus_extended/ — the "big data" layer of the corpus.

This is the Batch Layer of the Lambda Architecture:
  ingest_pushshift.py → data/parquet/corpus_extended/
  build_corpus.py --merge-extended → data/parquet/corpus_full/

Dataset: fddemarco/pushshift-reddit (HuggingFace)
  - Full Pushshift Reddit archive, 2005-2022
  - Streamed — no full download required
  - No account needed

Usage:
  python analytics/ingest_pushshift.py                      # full run, all 28 subs
  python analytics/ingest_pushshift.py --limit 100000       # cap at 100k rows (testing)
  python analytics/ingest_pushshift.py --subreddit shitposting  # single sub
  python analytics/ingest_pushshift.py --out data/parquet/corpus_extended
"""

import argparse
import os
import sys
from pathlib import Path

from datasets import load_dataset
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField,
    StringType, LongType, IntegerType, DoubleType, BooleanType
)

# ── Config ────────────────────────────────────────────────────────────────────

SUBREDDITS = {s.lower() for s in [
    'okbuddyretard', 'shitposting', 'imsorryjon',
    'cursedmemes', 'hmmm', 'surrealmemes',
    'deepfriedmemes', 'sbubby', 'nukedmemes',
    'angryupvote', 'meirl', 'me_irl',
    'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
    'deadmalls', 'thomasthetankengine', 'OSHA',
    'CrappyDesign', 'cursedcomics', 'cursedcomments',
    'analog_horror', '19684', 'backrooms',
    'oddlyterrifying', 'SCP', 'weirdcore', 'forbiddensnacks',
]}

SCORE_THRESHOLD = 10
BLOCKED_DOMAINS = {'alamy.com', 'gettyimages.com', 'shutterstock.com',
                   'istockphoto.com', 'dreamstime.com'}

HF_DATASET   = 'fddemarco/pushshift-reddit'
DEFAULT_OUT  = 'data/parquet/corpus_extended'
BATCH_SIZE   = 50_000   # rows to accumulate before logging progress

SCHEMA = StructType([
    StructField('id',           StringType(),  True),
    StructField('subreddit',    StringType(),  True),
    StructField('title',        StringType(),  True),
    StructField('score',        DoubleType(),  True),
    StructField('upvotes',      IntegerType(), True),
    StructField('num_comments', IntegerType(), True),
    StructField('created_utc',  LongType(),    True),
    StructField('url',          StringType(),  True),
    StructField('age_bucket',   StringType(),  True),   # decade: "2015s", "2020s" etc.
])

# ── Helpers ───────────────────────────────────────────────────────────────────

def _age_bucket(ts):
    """Map Unix timestamp to decade string for Spark partitioning."""
    if not ts:
        return 'unknown'
    year = int(ts) // (365 * 24 * 3600) + 1970
    decade = (year // 5) * 5
    return f'{decade}s'


def _is_blocked(url):
    url = url or ''
    return any(d in url for d in BLOCKED_DOMAINS)


def _extract(post):
    """Extract and normalise fields from a raw Pushshift post dict."""
    return {
        'id':           str(post.get('id') or ''),
        'subreddit':    str(post.get('subreddit') or '').lower(),
        'title':        str(post.get('title') or '').strip(),
        'score':        float(post.get('score') or 0),
        'upvotes':      int(post.get('score') or 0),
        'num_comments': int(post.get('num_comments') or 0),
        'created_utc':  int(post.get('created_utc') or 0),
        'url':          str(post.get('url') or ''),
        'age_bucket':   _age_bucket(post.get('created_utc')),
    }


def _is_valid(row):
    if not row['id'] or not row['title']:
        return False
    if row['score'] < SCORE_THRESHOLD:
        return False
    if _is_blocked(row['url']):
        return False
    return True

# ── Main ──────────────────────────────────────────────────────────────────────

def ingest(out_path: str, limit: int | None, target_subs: set):
    print(f'HuggingFace dataset : {HF_DATASET}')
    print(f'Target subreddits   : {len(target_subs)}')
    print(f'Row limit           : {limit or "none"}')
    print(f'Output              : {out_path}')
    print()

    print('Streaming dataset (this may take a moment to start)...')
    try:
        ds = load_dataset(HF_DATASET, streaming=True, split='train', trust_remote_code=True)
    except Exception as e:
        print(f'ERROR: could not load dataset: {e}')
        print('Make sure `datasets` is installed: pip install datasets>=2.19.0')
        sys.exit(1)

    spark = SparkSession.builder \
        .appName('unit7_ingest_pushshift') \
        .master('local[*]') \
        .config('spark.sql.shuffle.partitions', '8') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    rows = []
    seen_ids = set()
    total_seen = 0
    total_kept = 0

    for post in ds:
        total_seen += 1

        sub = str(post.get('subreddit') or '').lower()
        if sub not in target_subs:
            continue

        row = _extract(post)
        if not _is_valid(row):
            continue
        if row['id'] in seen_ids:
            continue

        seen_ids.add(row['id'])
        rows.append(row)
        total_kept += 1

        if total_seen % 1_000_000 == 0:
            print(f'  scanned {total_seen:,} posts — kept {total_kept:,} matching ...')

        if limit and total_kept >= limit:
            print(f'  --limit {limit} reached, stopping stream')
            break

    print(f'\nStream finished: scanned {total_seen:,} total, kept {total_kept:,} matching posts')

    if not rows:
        print('No posts collected — check subreddit names or dataset availability.')
        spark.stop()
        sys.exit(1)

    print('\nBuilding Spark DataFrame...')
    df = spark.createDataFrame(rows, schema=SCHEMA)

    # Re-apply dedup in Spark (defensive, streaming dedup by seen_ids should already handle it)
    df = df.dropDuplicates(['id'])

    # Derived column: unit7 scoring formula
    df = df.withColumn(
        'unit7_score',
        F.col('upvotes') + (F.col('num_comments') * 2)
    )

    total = df.count()
    print(f'Final row count after Spark dedup: {total:,}')

    print('\nPer-subreddit breakdown:')
    df.groupBy('subreddit') \
      .agg(
          F.count('*').alias('posts'),
          F.round(F.avg('score'), 1).alias('avg_score'),
          F.max('score').alias('max_score'),
      ) \
      .orderBy(F.desc('posts')) \
      .show(30, truncate=False)

    print('Score distribution:')
    df.select(
        F.percentile_approx('score', 0.25).alias('p25'),
        F.percentile_approx('score', 0.50).alias('p50'),
        F.percentile_approx('score', 0.75).alias('p75'),
        F.percentile_approx('score', 0.95).alias('p95'),
        F.max('score').alias('max'),
    ).show()

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    print(f'\nWriting parquet to {out_path}/ ...')
    df.write.mode('overwrite').partitionBy('age_bucket').parquet(out_path)

    print(f'Done. {total:,} posts written to {out_path}/')
    spark.stop()


def main():
    parser = argparse.ArgumentParser(description='Ingest Pushshift Reddit archive for UNIT-7 corpus')
    parser.add_argument('--out',        default=DEFAULT_OUT,
                        help=f'Output parquet directory (default: {DEFAULT_OUT})')
    parser.add_argument('--limit',      type=int, default=None,
                        help='Cap collected rows (for testing; default: unlimited)')
    parser.add_argument('--subreddit',  default=None,
                        help='Ingest a single subreddit only (for testing)')
    args = parser.parse_args()

    target = {args.subreddit.lower()} if args.subreddit else SUBREDDITS
    ingest(args.out, args.limit, target)


if __name__ == '__main__':
    main()
