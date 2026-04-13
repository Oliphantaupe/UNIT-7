#!/usr/bin/env python3
"""
analytics/ingest_pushshift.py

Downloads monthly parquet shards from the Pushshift Reddit archive on HuggingFace,
then filters to the 28 UNIT-7 subreddits using PySpark.

Dataset: fddemarco/pushshift-reddit
  Files: RS_YYYY-MM_NN.parquet (218 files, 2012-2018)
  Most target subreddits started 2016+ so --min-year defaults to 2016.

Strategy:
  1. List files in the HF repo, filter by year range
  2. Download matching shards to a local cache dir (skips already cached)
  3. Spark reads all shards in parallel, filters subreddit + score in one pass
  4. Writes corpus_extended/ partitioned by age_bucket

Usage:
  python analytics/ingest_pushshift.py                    # 2016-2018 (default)
  python analytics/ingest_pushshift.py --min-year 2015    # go back further
  python analytics/ingest_pushshift.py --skip-download    # re-filter cached shards
  python analytics/ingest_pushshift.py --out data/parquet/corpus_extended
"""

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download, list_repo_files
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# ── Config ────────────────────────────────────────────────────────────────────

SUBREDDITS = [s.lower() for s in [
    'okbuddyretard', 'shitposting', 'imsorryjon',
    'cursedmemes', 'hmmm', 'surrealmemes',
    'deepfriedmemes', 'sbubby', 'nukedmemes',
    'angryupvote', 'meirl', 'me_irl',
    'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
    'deadmalls', 'thomasthetankengine', 'OSHA',
    'CrappyDesign', 'cursedcomics', 'cursedcomments',
    'analog_horror', '19684', 'backrooms',
    'oddlyterrifying', 'SCP', 'weirdcore', 'forbiddensnacks',
]]

SCORE_THRESHOLD = 10
BLOCKED_DOMAINS = {'alamy.com', 'gettyimages.com', 'shutterstock.com',
                   'istockphoto.com', 'dreamstime.com'}

HF_REPO     = 'fddemarco/pushshift-reddit'
CACHE_DIR   = 'data/pushshift_cache'
DEFAULT_OUT = 'data/parquet/corpus_extended'
DEFAULT_MIN_YEAR = 2016   # most target subs founded 2016-2018
DEFAULT_MAX_YEAR = 2018   # dataset ends 2018


# ── Download ──────────────────────────────────────────────────────────────────

def list_shards(min_year: int, max_year: int) -> list[str]:
    """Return HF repo filenames matching the year range."""
    print(f'Listing files in {HF_REPO} ...')
    all_files = [
        f for f in list_repo_files(HF_REPO, repo_type='dataset')
        if f.endswith('.parquet') and f.startswith('data/RS_')
    ]
    filtered = []
    for f in all_files:
        try:
            year = int(f.split('RS_')[1][:4])
            if min_year <= year <= max_year:
                filtered.append(f)
        except (IndexError, ValueError):
            pass
    filtered.sort()
    print(f'  {len(all_files)} total shards in repo, {len(filtered)} in {min_year}–{max_year}')
    return filtered


def download_shards(filenames: list[str], cache_dir: str) -> list[str]:
    """Download shards to cache_dir, skipping already-cached files."""
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    paths = []
    for i, filename in enumerate(filenames, 1):
        local = Path(cache_dir) / Path(filename).name
        if local.exists():
            print(f'  [{i}/{len(filenames)}] cached: {local.name}')
            paths.append(str(local))
            continue
        print(f'  [{i}/{len(filenames)}] downloading {filename} ...')
        downloaded = hf_hub_download(
            repo_id=HF_REPO,
            filename=filename,
            repo_type='dataset',
            local_dir=cache_dir,
            local_dir_use_symlinks=False,
        )
        paths.append(downloaded)
    return paths


# ── Spark filter + write ──────────────────────────────────────────────────────

def process(shard_paths: list[str], out_path: str):
    spark = SparkSession.builder \
        .appName('unit7_ingest_pushshift') \
        .master('local[*]') \
        .config('spark.sql.shuffle.partitions', '8') \
        .config('spark.driver.memory', '4g') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    print(f'\nReading {len(shard_paths)} shards with Spark...')
    df = spark.read.parquet(*shard_paths)

    print('Schema:')
    df.printSchema()

    # Filter
    df = df.filter(F.lower(F.col('subreddit')).isin(SUBREDDITS))
    df = df.filter(F.col('score') >= SCORE_THRESHOLD)
    for domain in BLOCKED_DOMAINS:
        df = df.filter(~F.col('url').contains(domain))

    # Select + derive
    df = (
        df
        .select(
            F.col('id').cast('string'),
            F.lower(F.col('subreddit')).alias('subreddit'),
            F.col('title').cast('string'),
            F.col('score').cast('double'),
            F.col('num_comments').cast('int'),
            F.col('created_utc').cast('long'),
            F.col('url').cast('string'),
        )
        .dropDuplicates(['id'])
        .withColumn('unit7_score', F.col('score') + (F.col('num_comments') * 2))
        .withColumn(
            'age_bucket',
            F.concat(
                ((F.col('created_utc') / (365.25 * 24 * 3600) + 1970).cast('int') / 5).cast('int') * 5,
                F.lit('s')
            )
        )
        .na.drop(subset=['id', 'title'])
    )

    total = df.count()
    print(f'\nFiltered: {total:,} posts')

    print('\nPer-subreddit breakdown:')
    df.groupBy('subreddit') \
      .agg(F.count('*').alias('posts'), F.round(F.avg('score'), 1).alias('avg_score')) \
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

    Path(out_path).mkdir(parents=True, exist_ok=True)
    print(f'Writing to {out_path}/ ...')
    df.write.mode('overwrite').partitionBy('age_bucket').parquet(out_path)
    print(f'Done. {total:,} posts written.')
    spark.stop()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Ingest Pushshift Reddit archive for UNIT-7 corpus')
    parser.add_argument('--out',           default=DEFAULT_OUT)
    parser.add_argument('--cache-dir',     default=CACHE_DIR)
    parser.add_argument('--min-year',      type=int, default=DEFAULT_MIN_YEAR,
                        help=f'Oldest year to download (default: {DEFAULT_MIN_YEAR})')
    parser.add_argument('--max-year',      type=int, default=DEFAULT_MAX_YEAR,
                        help=f'Newest year to download (default: {DEFAULT_MAX_YEAR})')
    parser.add_argument('--skip-download', action='store_true',
                        help='Skip download, use already-cached shards in --cache-dir')
    args = parser.parse_args()

    print(f'Dataset     : {HF_REPO}')
    print(f'Year range  : {args.min_year}–{args.max_year}')
    print(f'Subreddits  : {len(SUBREDDITS)}')
    print(f'Cache dir   : {args.cache_dir}')
    print(f'Output      : {args.out}')
    print()

    if args.skip_download:
        shard_paths = sorted(str(p) for p in Path(args.cache_dir).glob('*.parquet'))
        if not shard_paths:
            print(f'ERROR: no parquet files in {args.cache_dir}')
            sys.exit(1)
        print(f'Using {len(shard_paths)} cached shards (--skip-download)')
    else:
        filenames = list_shards(args.min_year, args.max_year)
        if not filenames:
            print('No shards matched the year range.')
            sys.exit(1)
        print(f'\nDownloading {len(filenames)} shards (skips cached):')
        shard_paths = download_shards(filenames, args.cache_dir)

    process(shard_paths, args.out)


if __name__ == '__main__':
    main()
