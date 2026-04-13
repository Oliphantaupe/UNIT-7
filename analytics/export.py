"""
SQLite → Parquet export for Databricks ingestion.

Uses PySpark to write columnar Parquet files — matches what Databricks expects
and gives proper schema enforcement and compression.

Usage:
    python analytics/export.py [--output-dir data/parquet]

Writes three Parquet directories:
    posts/
    observations/
    seen_ids/

These are the input for analytics/notebook_poc.ipynb on Databricks CE.
Upload to Databricks DBFS: dbfs:/FileStore/unit7/
"""
import argparse
import os
import sqlite3
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType,
)


DB_PATH = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')

SCHEMAS = {
    'posts': StructType([
        StructField('id',           StringType(),  True),
        StructField('type',         StringType(),  True),
        StructField('caption',      StringType(),  True),
        StructField('description',  StringType(),  True),
        StructField('subreddit',    StringType(),  True),
        StructField('reddit_score', IntegerType(), True),
        StructField('media_id',     StringType(),  True),
        StructField('timestamp',    StringType(),  True),
    ]),
    'observations': StructType([
        StructField('id',         StringType(),  True),
        StructField('post_id',    StringType(),  True),
        StructField('post_title', StringType(),  True),
        StructField('text',       StringType(),  True),
        StructField('timestamp',  StringType(),  True),
    ]),
    'seen_ids': StructType([
        StructField('post_id',   StringType(), True),
        StructField('timestamp', StringType(), True),
    ]),
}

QUERIES = {
    'posts':        'SELECT id, type, caption, description, subreddit, reddit_score, media_id, timestamp FROM posts',
    'observations': 'SELECT CAST(id AS TEXT) AS id, post_id, post_title, text, timestamp FROM observations',
    'seen_ids':     'SELECT post_id, timestamp FROM seen_ids',
}


def export(output_dir: Path):
    if not Path(DB_PATH).exists():
        raise FileNotFoundError(f'Database not found: {DB_PATH}. Run the bot first.')

    output_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    spark = SparkSession.builder \
        .appName('unit7_export') \
        .master('local[*]') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    for name, query in QUERIES.items():
        rows = [dict(r) for r in conn.execute(query).fetchall()]
        schema = SCHEMAS[name]
        df = spark.createDataFrame(rows, schema=schema)
        out_path = output_dir / name
        df.write.mode('overwrite').parquet(str(out_path))
        print(f'  {name}: {df.count()} rows -> {out_path}/')

    conn.close()
    spark.stop()
    print(f'\nExport complete. Upload {output_dir}/ to Databricks DBFS (dbfs:/FileStore/unit7/).')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Export UNIT-7 SQLite to Parquet via Spark')
    parser.add_argument('--output-dir', default='data/parquet', help='Output directory')
    args = parser.parse_args()
    export(Path(args.output_dir))
