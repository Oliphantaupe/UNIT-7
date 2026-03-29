"""
Spark Structured Streaming consumer — Stage 3 (due May 24).

Reads from the `reddit_posts` Kafka topic, scores posts in real time using
the same formula as the live bot, and writes the top-ranked posts into the
`content_pool` SQLite table via a foreachBatch sink.

The live bot can optionally draw from this table instead of hitting Reddit
on each run — keeping the pool always fresh without blocking the main run.

Run with Docker Kafka:
    docker-compose up -d kafka
    python analytics/streaming/producer.py &
    python analytics/streaming/consumer.py
"""
import json
import os
import sqlite3

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, DoubleType
)

KAFKA_BOOTSTRAP = os.environ.get('KAFKA_BOOTSTRAP', 'localhost:9092')
TOPIC = 'reddit_posts'
DB_PATH = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')

POOL_SCHEMA = """
CREATE TABLE IF NOT EXISTS content_pool (
    id TEXT PRIMARY KEY,
    subreddit TEXT NOT NULL,
    title TEXT,
    url TEXT NOT NULL,
    upvotes INTEGER,
    comments INTEGER,
    age_hours REAL,
    score REAL,
    post_hint TEXT,
    fetched_at TEXT NOT NULL
)
"""

POST_SCHEMA = StructType([
    StructField('id', StringType()),
    StructField('subreddit', StringType()),
    StructField('title', StringType()),
    StructField('url', StringType()),
    StructField('upvotes', IntegerType()),
    StructField('comments', IntegerType()),
    StructField('age_hours', DoubleType()),
    StructField('score', DoubleType()),
    StructField('post_hint', StringType()),
    StructField('fetched_at', StringType()),
])


def write_to_sqlite(batch_df: DataFrame, batch_id: int):
    rows = batch_df.collect()
    if not rows:
        return

    conn = sqlite3.connect(DB_PATH)
    conn.execute(POOL_SCHEMA)

    inserted = 0
    for r in rows:
        try:
            conn.execute(
                "INSERT OR REPLACE INTO content_pool "
                "(id, subreddit, title, url, upvotes, comments, age_hours, score, post_hint, fetched_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (r.id, r.subreddit, r.title, r.url, r.upvotes, r.comments,
                 r.age_hours, r.score, r.post_hint, r.fetched_at)
            )
            inserted += 1
        except Exception as e:
            print(f"  sqlite insert error: {e}")

    conn.commit()
    conn.close()
    print(f"[batch {batch_id}] wrote {inserted} posts to content_pool")


def run():
    spark = (
        SparkSession.builder
        .appName('unit7_streaming_consumer')
        .master('local[2]')
        .config('spark.jars.packages', 'org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0')
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel('WARN')

    raw = (
        spark.readStream
        .format('kafka')
        .option('kafka.bootstrap.servers', KAFKA_BOOTSTRAP)
        .option('subscribe', TOPIC)
        .option('startingOffsets', 'latest')
        .load()
    )

    # Parse JSON payload
    parsed = raw.select(
        F.from_json(F.col('value').cast('string'), POST_SCHEMA).alias('data')
    ).select('data.*')

    # Re-score: recalculate with freshness at ingest time
    # age_hours was set at fetch time; score formula is the same
    scored = parsed.withColumn(
        'score',
        F.col('upvotes') + (F.col('comments') * 2) - (F.col('age_hours') * 5)
    )

    query = (
        scored.writeStream
        .outputMode('update')
        .foreachBatch(write_to_sqlite)
        .option('checkpointLocation', '/tmp/unit7_checkpoint')
        .trigger(processingTime='30 seconds')
        .start()
    )

    print(f"Streaming consumer running. Reading from topic: {TOPIC}")
    print(f"Writing to: {DB_PATH} → content_pool table")
    print("Ctrl+C to stop.")
    query.awaitTermination()


if __name__ == '__main__':
    run()
