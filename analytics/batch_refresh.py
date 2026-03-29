"""
Batch content pool refresh — Stage 2 (due May 10).

Reads Reddit posts from all 15 subreddits using the public JSON API,
scores them with the same formula as the live bot, and writes the top
50 per subreddit into the SQLite `content_pool` table.

The bot can optionally read from this pre-fetched pool instead of hitting
Reddit live on each run — useful if Reddit rate-limits the Render IP.

Run locally with PySpark (not on Render):
    python analytics/batch_refresh.py [--db path/to/unit7.db]

Schedule weekly (cron or manually):
    0 6 * * 1  python analytics/batch_refresh.py
"""
import argparse
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

try:
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F
    from pyspark.sql.types import (
        StructType, StructField, StringType, IntegerType, DoubleType, LongType
    )
    SPARK_AVAILABLE = True
except ImportError:
    SPARK_AVAILABLE = False

DB_PATH = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')
KNOWLEDGE_PATH = Path(__file__).parent.parent / 'knowledge.json'

SUBREDDITS = [
    'okbuddyretard', 'shitposting', 'imsorryjon', 'cursedmemes', 'hmmm',
    'surrealmemes', 'deepfriedmemes', 'sbubby', 'nukedmemes', 'angryupvote',
    'meirl', 'me_irl', 'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
]

BLOCKED_DOMAINS = {'alamy.com', 'gettyimages.com', 'shutterstock.com', 'istockphoto.com', 'dreamstime.com'}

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

HEADERS = {'User-Agent': 'UNIT-7 batch-refresh/1.0'}


def fetch_subreddit(subreddit: str, limit: int = 100) -> list[dict]:
    url = f'https://www.reddit.com/r/{subreddit}/hot.json?limit={limit}'
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"  [{subreddit}] fetch failed: {e}")
        return []

    posts = []
    now = datetime.now(timezone.utc).timestamp()
    for item in data.get('data', {}).get('children', []):
        p = item.get('data', {})
        if not p.get('url'):
            continue
        if any(d in p.get('url', '') for d in BLOCKED_DOMAINS):
            continue
        if p.get('post_hint') not in ('image', 'hosted:video'):
            continue
        age_hours = (now - p.get('created_utc', now)) / 3600
        upvotes = p.get('ups', 0)
        comments = p.get('num_comments', 0)
        score = upvotes + (comments * 2) - (age_hours * 5)
        posts.append({
            'id': p['id'],
            'subreddit': subreddit,
            'title': p.get('title', ''),
            'url': p['url'],
            'upvotes': upvotes,
            'comments': comments,
            'age_hours': round(age_hours, 2),
            'score': round(score, 2),
            'post_hint': p.get('post_hint', ''),
            'fetched_at': datetime.utcnow().isoformat(),
        })

    posts.sort(key=lambda x: x['score'], reverse=True)
    return posts[:50]


def refresh_with_spark(db_path: str):
    spark = SparkSession.builder.appName('unit7_batch_refresh').master('local[*]').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    schema = StructType([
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

    all_posts = []
    for i, sub in enumerate(SUBREDDITS):
        print(f"  fetching r/{sub}... ({i+1}/{len(SUBREDDITS)})")
        posts = fetch_subreddit(sub)
        all_posts.extend(posts)
        if i < len(SUBREDDITS) - 1:
            time.sleep(1.5)  # be polite to Reddit

    if not all_posts:
        print("No posts fetched. Exiting.")
        spark.stop()
        return

    df = spark.createDataFrame(all_posts, schema=schema)

    # Score and re-rank with Spark
    df = df.withColumn('score', F.col('score').cast(DoubleType()))

    print(f"\nTotal fetched: {df.count()} posts across {len(SUBREDDITS)} subreddits")

    # Top 5 per subreddit by score
    from pyspark.sql.window import Window
    w = Window.partitionBy('subreddit').orderBy(F.desc('score'))
    top = df.withColumn('rank', F.row_number().over(w)).filter(F.col('rank') <= 50)

    print("\nTop posts per subreddit:")
    top.groupBy('subreddit').agg(
        F.count('*').alias('posts'),
        F.round(F.avg('score'), 0).alias('avg_score'),
        F.round(F.max('score'), 0).alias('best_score'),
    ).orderBy(F.desc('best_score')).show(20)

    # Write to SQLite
    conn = sqlite3.connect(db_path)
    conn.execute(POOL_SCHEMA)
    conn.execute("DELETE FROM content_pool")  # replace entire pool
    top_rows = top.drop('rank').collect()
    conn.executemany(
        "INSERT OR REPLACE INTO content_pool "
        "(id, subreddit, title, url, upvotes, comments, age_hours, score, post_hint, fetched_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(r.id, r.subreddit, r.title, r.url, r.upvotes, r.comments,
          r.age_hours, r.score, r.post_hint, r.fetched_at) for r in top_rows]
    )
    conn.commit()
    conn.close()

    print(f"\nPool refreshed: {len(top_rows)} posts written to {db_path}")
    spark.stop()


def refresh_plain(db_path: str):
    """Fallback — no Spark, plain Python + SQLite."""
    all_posts = []
    for i, sub in enumerate(SUBREDDITS):
        print(f"  fetching r/{sub}... ({i+1}/{len(SUBREDDITS)})")
        posts = fetch_subreddit(sub)
        all_posts.extend(posts)
        if i < len(SUBREDDITS) - 1:
            time.sleep(1.5)

    conn = sqlite3.connect(db_path)
    conn.execute(POOL_SCHEMA)
    conn.execute("DELETE FROM content_pool")
    conn.executemany(
        "INSERT OR REPLACE INTO content_pool "
        "(id, subreddit, title, url, upvotes, comments, age_hours, score, post_hint, fetched_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(p['id'], p['subreddit'], p['title'], p['url'], p['upvotes'], p['comments'],
          p['age_hours'], p['score'], p['post_hint'], p['fetched_at']) for p in all_posts]
    )
    conn.commit()
    conn.close()
    print(f"Pool refreshed: {len(all_posts)} posts written to {db_path} (no Spark)")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='UNIT-7 batch content pool refresh')
    parser.add_argument('--db', default=DB_PATH, help='Path to unit7.db')
    parser.add_argument('--no-spark', action='store_true', help='Skip PySpark, use plain Python')
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.db) or '.', exist_ok=True)

    if SPARK_AVAILABLE and not args.no_spark:
        print("Running with PySpark...")
        refresh_with_spark(args.db)
    else:
        print("Running without PySpark (fallback mode)...")
        refresh_plain(args.db)
