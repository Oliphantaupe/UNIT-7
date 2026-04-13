#!/usr/bin/env python3
"""
analytics/ingest_pushshift.py

Downloads the Pushshift Reddit archive from HuggingFace as pre-built parquet shards,
then filters to the 28 UNIT-7 subreddits using PySpark.

This is much faster than streaming: Spark reads all shards in parallel, pushes down
the subreddit filter at the parquet level, and writes corpus_extended/ in one pass.

Dataset: fddemarco/pushshift-reddit — 8 parquet shards, ~25 GB total
  https://huggingface.co/datasets/fddemarco/pushshift-reddit

Usage:
  python analytics/ingest_pushshift.py                   # full run
  python analytics/ingest_pushshift.py --skip-download   # re-filter already downloaded shards
  python analytics/ingest_pushshift.py --out data/parquet/corpus_extended
"""

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download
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

HF_REPO      = 'fddemarco/pushshift-reddit'
N_SHARDS     = 8
SHARD_FMT    = 'data/train-{i:05d}-of-{n:05d}.parquet'
CACHE_DIR    = 'data/pushshift_cache'
DEFAULT_OUT  = 'data/parquet/corpus_extended'


# ── Download ──────────────────────────────────────────────────────────────────

def download_shards(cache_dir: str) -> list[str]:
    """Download all parquet shards from HuggingFace. Returns list of local paths."""
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(N_SHARDS):
        filename = SHARD_FMT.format(i=i, n=N_SHARDS)
        local = Path(cache_dir) / Path(filename).name
        if local.exists():
            print(f'  shard {i}: already cached ({local})')
            paths.append(str(local))
            continue
        print(f'  shard {i}: downloading {filename} ...')
        downloaded = hf_hub_download(
            repo_id=HF_REPO,
            filename=filename,
            repo_type='dataset',
            local_dir=cache_dir,
        )
        paths.append(downloaded)
        print(f'  shard {i}: done → {downloaded}')
    return paths


# ── Main ──────────────────────────────────────────────────────────────────────

def ingest(out_path: str, cache_dir: str, skip_download: bool):
    print(f'Dataset     : {HF_REPO}')
    print(f'Subreddits  : {len(SUBREDDITS)}')
    print(f'Cache dir   : {cache_dir}')
    print(f'Output      : {out_path}')
    print()

    # 1. Download shards
    if skip_download:
        shard_paths = sorted(Path(cache_dir).glob('*.parquet'))
        if not shard_paths:
            print(f'ERROR: --skip-download set but no parquet files found in {cache_dir}')
            sys.exit(1)
        shard_paths = [str(p) for p in shard_paths]
        print(f'Skipping download — using {len(shard_paths)} cached shards in {cache_dir}')
    else:
        print(f'Downloading {N_SHARDS} shards (~25 GB total, skips already cached):')
        shard_paths = download_shards(cache_dir)

    print(f'\n{len(shard_paths)} shards ready. Starting Spark...\n')

    # 2. Spark reads all shards in parallel, filters at parquet level
    spark = SparkSession.builder \
        .appName('unit7_ingest_pushshift') \
        .master('local[*]') \
        .config('spark.sql.shuffle.partitions', '8') \
        .config('spark.driver.memory', '4g') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    df = spark.read.parquet(*shard_paths)

    print('Raw schema:')
    df.printSchema()
    print(f'Raw shard count (before filter): {df.count():,}')

    # 3. Filter: target subreddits, min score, no stock photo domains
    df = df.filter(F.lower(F.col('subreddit')).isin(SUBREDDITS))
    df = df.filter(F.col('score') >= SCORE_THRESHOLD)
    for domain in BLOCKED_DOMAINS:
        df = df.filter(~F.col('url').contains(domain))

    # 4. Select + derive columns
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
    print(f'\nFiltered: {total:,} posts across {len(SUBREDDITS)} subreddits')

    # 5. Stats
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

    # 6. Write
    Path(out_path).mkdir(parents=True, exist_ok=True)
    print(f'\nWriting to {out_path}/ ...')
    df.write.mode('overwrite').partitionBy('age_bucket').parquet(out_path)

    print(f'Done. {total:,} posts written to {out_path}/')
    spark.stop()


def main():
    parser = argparse.ArgumentParser(description='Ingest Pushshift Reddit archive for UNIT-7 corpus')
    parser.add_argument('--out',           default=DEFAULT_OUT,
                        help=f'Output parquet directory (default: {DEFAULT_OUT})')
    parser.add_argument('--cache-dir',     default=CACHE_DIR,
                        help=f'Local dir to store downloaded shards (default: {CACHE_DIR})')
    parser.add_argument('--skip-download', action='store_true',
                        help='Skip download, use already-cached shards in --cache-dir')
    args = parser.parse_args()

    ingest(args.out, args.cache_dir, args.skip_download)


if __name__ == '__main__':
    main()
