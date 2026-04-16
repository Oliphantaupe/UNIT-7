#!/usr/bin/env python3
"""
analytics/train_predictor.py

Trains a post performance predictor on the corpus using PySpark MLlib and
stores predictions for every post in SQLite, for display in the dashboard
Corpus tab.

Target variable: score percentile rank within subreddit (0–1).
  Normalized so r/shitposting (avg 15k) and r/nosleep (avg 250) are
  directly comparable — both answer "how good is this for its subreddit?"

Model: GBTRegressor (PySpark MLlib) — gradient-boosted trees, distributed
  training on the full 1.28M-post corpus.

Features available at prediction time (before a post is submitted):
  - Subreddit identity (StringIndexer)
  - Title: length, word count, caps ratio, ? and ! markers, all-lowercase
  - Post type: has body text (text post vs image post)
  - Domain: i.redd.it / imgur / youtube / self / other
  - Temporal: hour of day, day of week, month, year

Usage:
  python analytics/train_predictor.py
  python analytics/train_predictor.py --corpus data/parquet/corpus_extended/part-00000.parquet
  python analytics/train_predictor.py --no-save   # dry run, prints metrics only
"""

import argparse
import os
import pickle
import sqlite3
import sys
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window
from pyspark.ml.feature import StringIndexer, VectorAssembler
from pyspark.ml.regression import GBTRegressor
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml import Pipeline

DEFAULT_CORPUS = 'data/parquet/corpus_extended/part-00000.parquet'
DEFAULT_DB     = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')
DEFAULT_MODEL  = 'data/predictor.pkl'

DOMAIN_TYPES = ['reddit_img', 'reddit_vid', 'imgur', 'youtube', 'self', 'other']

CORPUS_PRED_SCHEMA = """
CREATE TABLE IF NOT EXISTS corpus_predictions (
    id           TEXT PRIMARY KEY,
    subreddit    TEXT NOT NULL,
    title        TEXT NOT NULL,
    score        REAL,
    created_utc  INTEGER,
    actual_pct   REAL,
    predicted_pct REAL
)
"""

FEATURE_COLS = [
    'title_len', 'title_words', 'has_question', 'has_exclaim',
    'caps_ratio', 'all_lower', 'has_body',
    'domain_reddit_img', 'domain_reddit_vid', 'domain_imgur',
    'domain_youtube', 'domain_self', 'domain_other',
    'hour', 'dow', 'month', 'year',
    'subreddit_enc',
]


# ── Feature engineering ───────────────────────────────────────────────────────

def add_features(sdf):
    """Add all feature columns to a Spark DataFrame using SQL functions."""

    # Title text signals
    sdf = sdf.withColumn('title_len',    F.length('title').cast('double'))
    sdf = sdf.withColumn('title_words',  F.size(F.split('title', '\\s+')).cast('double'))
    sdf = sdf.withColumn('has_question', F.col('title').contains('?').cast('double'))
    sdf = sdf.withColumn('has_exclaim',  F.col('title').contains('!').cast('double'))
    sdf = sdf.withColumn('all_lower',    (F.col('title') == F.lower('title')).cast('double'))

    # Caps ratio — regex-based, no UDF needed
    upper_count = F.length(F.regexp_replace('title', '[^A-Z]', ''))
    alpha_count = F.greatest(F.length(F.regexp_replace('title', '[^a-zA-Z]', '')), F.lit(1))
    sdf = sdf.withColumn('caps_ratio', (upper_count / alpha_count).cast('double'))

    # Post type
    sdf = sdf.withColumn('has_body', (F.length('selftext') > 10).cast('double'))

    # Domain one-hot
    d = F.lower(F.col('domain'))
    domain_type = (
        F.when(d.contains('i.redd.it'),   'reddit_img')
         .when(d.contains('v.redd.it'),   'reddit_vid')
         .when(d.contains('imgur.com'),    'imgur')
         .when(d.contains('youtube.com') | d.contains('youtu.be'), 'youtube')
         .when(d.contains('reddit.com'),   'self')
         .otherwise('other')
    )
    sdf = sdf.withColumn('domain_type', domain_type)
    for dt in DOMAIN_TYPES:
        sdf = sdf.withColumn(f'domain_{dt}', (F.col('domain_type') == dt).cast('double'))

    # Temporal
    ts = F.from_unixtime(F.col('created_utc'))
    sdf = sdf.withColumn('hour',  F.hour(ts).cast('double'))
    sdf = sdf.withColumn('dow',   F.dayofweek(ts).cast('double'))
    sdf = sdf.withColumn('month', F.month(ts).cast('double'))
    sdf = sdf.withColumn('year',  F.year(ts).cast('double'))

    return sdf


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Train UNIT-7 post performance predictor (PySpark MLlib)')
    parser.add_argument('--corpus',  default=DEFAULT_CORPUS,
                        help=f'Corpus parquet path (default: {DEFAULT_CORPUS})')
    parser.add_argument('--db',      default=DEFAULT_DB,
                        help=f'SQLite path (default: {DEFAULT_DB})')
    parser.add_argument('--model',   default=DEFAULT_MODEL,
                        help=f'Model metadata output path (default: {DEFAULT_MODEL})')
    parser.add_argument('--no-save', action='store_true',
                        help='Dry run — print metrics, skip DB write and model save')
    args = parser.parse_args()

    # ── Spark session ────────────────────────────────────────────────────────
    spark = SparkSession.builder \
        .appName('unit7_train_predictor') \
        .master('local[*]') \
        .config('spark.driver.memory', '4g') \
        .config('spark.driver.extraJavaOptions', '-Xss8m -XX:MaxDirectMemorySize=6g') \
        .config('spark.sql.shuffle.partitions', '16') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    # ── Load corpus ──────────────────────────────────────────────────────────
    print(f'Loading corpus: {args.corpus}')
    sdf = spark.read.parquet(args.corpus)

    # Ensure optional columns exist
    for col in ['selftext', 'domain']:
        if col not in sdf.columns:
            sdf = sdf.withColumn(col, F.lit(''))
    sdf = sdf.fillna({'selftext': '', 'domain': '', 'title': ''})

    total = sdf.count()
    n_subs = sdf.select('subreddit').distinct().count()
    print(f'  {total:,} posts across {n_subs} subreddits')

    # ── Target: percentile rank within subreddit ─────────────────────────────
    print('Computing score percentiles per subreddit...')
    w = Window.partitionBy('subreddit').orderBy('score')
    sdf = sdf.withColumn('actual_pct', F.percent_rank().over(w))

    # ── Feature engineering ──────────────────────────────────────────────────
    print('Extracting features...')
    sdf = add_features(sdf)
    print(f'  {len(FEATURE_COLS)} features: {FEATURE_COLS}')

    # Drop heavy text columns — selftext/url/domain already encoded as features.
    # Keeps memory manageable for full-corpus scoring later.
    keep = ['id', 'subreddit', 'title', 'score', 'created_utc', 'actual_pct'] + \
           [c for c in FEATURE_COLS if c != 'subreddit_enc']
    sdf = sdf.select(*keep).cache()
    sdf.count()  # materialize the cache

    # ── ML Pipeline ──────────────────────────────────────────────────────────
    indexer = StringIndexer(
        inputCol='subreddit', outputCol='subreddit_enc', handleInvalid='keep'
    )
    assembler = VectorAssembler(
        inputCols=FEATURE_COLS, outputCol='features'
    )
    gbt = GBTRegressor(
        featuresCol='features',
        labelCol='actual_pct',
        predictionCol='predicted_pct',
        maxIter=100,
        maxDepth=6,
        maxBins=64,
        stepSize=0.05,
        minInstancesPerNode=50,
        seed=42,
    )
    pipeline = Pipeline(stages=[indexer, assembler, gbt])

    # ── Train / test split ───────────────────────────────────────────────────
    train_df, test_df = sdf.randomSplit([0.8, 0.2], seed=42)
    train_count = train_df.count()
    test_count  = test_df.count()

    print(f'\nTraining GBTRegressor on {train_count:,} posts (test: {test_count:,})...')
    model = pipeline.fit(train_df)

    # ── Evaluate ─────────────────────────────────────────────────────────────
    predictions = model.transform(test_df)

    r2_eval  = RegressionEvaluator(labelCol='actual_pct', predictionCol='predicted_pct', metricName='r2')
    mae_eval = RegressionEvaluator(labelCol='actual_pct', predictionCol='predicted_pct', metricName='mae')

    r2  = r2_eval.evaluate(predictions)
    mae = mae_eval.evaluate(predictions)

    print(f'\nTest-set performance:')
    print(f'  R²  : {r2:.4f}')
    print(f'  MAE : {mae:.4f}  (avg error in percentile points)')

    # Bucket accuracy
    top_row    = predictions.filter(F.col('predicted_pct') >= 0.75).agg(F.avg('actual_pct')).collect()[0][0]
    bottom_row = predictions.filter(F.col('predicted_pct') <  0.25).agg(F.avg('actual_pct')).collect()[0][0]
    print(f'  Avg actual pct of top-25% predicted    : {top_row:.3f}')
    print(f'  Avg actual pct of bottom-25% predicted : {bottom_row:.3f}')

    # Feature importances
    gbt_model   = model.stages[-1]
    importances = gbt_model.featureImportances.toArray()
    imps = sorted(zip(FEATURE_COLS, importances), key=lambda x: x[1], reverse=True)
    print(f'\nFeature importances:')
    for name, imp in imps[:12]:
        bar = '█' * int(imp * 60)
        print(f'  {name:<22} {imp:.4f}  {bar}')

    if args.no_save:
        print('\n--no-save: skipping write')
        spark.stop()
        return

    # ── Predict on full corpus ───────────────────────────────────────────────
    print(f'\nScoring all {total:,} corpus posts...')
    full_preds = model.transform(sdf)

    # Clip predictions to [0, 1]
    full_preds = full_preds.withColumn(
        'predicted_pct',
        F.greatest(F.least(F.col('predicted_pct'), F.lit(1.0)), F.lit(0.0))
    )

    # ── Convert to pandas for SQLite write (Windows-safe) ────────────────────
    print('Converting to pandas...')
    result_pdf = full_preds.select(
        'id', 'subreddit', 'title', 'score', 'created_utc', 'actual_pct', 'predicted_pct'
    ).toPandas()

    spark.stop()

    # ── Save model metadata ──────────────────────────────────────────────────
    Path(args.model).parent.mkdir(parents=True, exist_ok=True)
    payload = {
        'framework':           'pyspark_gbt',
        'feature_names':       FEATURE_COLS,
        'feature_importances': dict(zip(FEATURE_COLS, importances)),
        'metrics':             {'mae': mae, 'r2': r2},
    }
    with open(args.model, 'wb') as f:
        pickle.dump(payload, f)
    print(f'Model metadata saved: {args.model}')

    # ── Write predictions to SQLite ──────────────────────────────────────────
    print(f'Writing {len(result_pdf):,} predictions to SQLite: {args.db}')
    os.makedirs(os.path.dirname(args.db) if os.path.dirname(args.db) else '.', exist_ok=True)
    conn = sqlite3.connect(args.db)
    conn.execute(CORPUS_PRED_SCHEMA)
    conn.execute('DELETE FROM corpus_predictions')

    cols = ['id', 'subreddit', 'title', 'score', 'created_utc', 'actual_pct', 'predicted_pct']
    conn.executemany(
        'INSERT OR IGNORE INTO corpus_predictions VALUES (?,?,?,?,?,?,?)',
        result_pdf[cols].itertuples(index=False, name=None),
    )
    conn.commit()
    count = conn.execute('SELECT COUNT(*) FROM corpus_predictions').fetchone()[0]
    conn.close()

    print(f'  {count:,} rows written')
    print(f'\nDone. R²={r2:.4f}')
    print('Next: restart dashboard — Corpus tab will show predictions')


if __name__ == '__main__':
    main()
