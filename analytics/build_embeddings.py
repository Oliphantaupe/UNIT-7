#!/usr/bin/env python3
"""
analytics/build_embeddings.py

Embeds the corpus titles using sentence-transformers, builds a FAISS index,
precomputes top-5 nearest neighbors for every post, and stores them in SQLite.

Run this after build_corpus.py. Designed to run locally (4080) or on Databricks.
Never runs on Render — results are precomputed and stored in the DB.

Output:
  db/unit7.db          — corpus_neighbors table (used by the bot at runtime)
  data/faiss_index.bin — saved FAISS index (for inspection or future re-use)

Usage:
  python analytics/build_embeddings.py
  python analytics/build_embeddings.py --corpus data/parquet/corpus.parquet
  python analytics/build_embeddings.py --batch-size 512
"""

import argparse
import json
import os
import sqlite3
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, FloatType
)
from sentence_transformers import SentenceTransformer

DEFAULT_CORPUS = 'data/parquet/corpus.parquet'
DEFAULT_DB     = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')
DEFAULT_INDEX  = 'data/faiss_index.bin'
MODEL_NAME     = 'sentence-transformers/all-MiniLM-L6-v2'
N_NEIGHBORS    = 5

NEIGHBORS_SCHEMA = """
CREATE TABLE IF NOT EXISTS corpus_neighbors (
    post_id TEXT PRIMARY KEY,
    neighbor_titles TEXT NOT NULL,
    neighbor_subreddits TEXT NOT NULL,
    similarity_scores TEXT NOT NULL
);
"""


def embed(titles, model, batch_size):
    print(f'embedding {len(titles)} titles in batches of {batch_size}...')
    embeddings = model.encode(
        titles,
        batch_size=batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,   # required for cosine via IndexFlatIP
    )
    return embeddings.astype('float32')


def build_index(embeddings):
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)   # inner product on normalized vectors = cosine
    index.add(embeddings)
    print(f'faiss index built: {index.ntotal} vectors, dim={dim}')
    return index


def search_neighbors(index, embeddings, n):
    """
    For each vector, find top-(n+1) neighbors (includes self), then drop self.
    Returns (scores, indices) each of shape (N, n).
    """
    print(f'searching top-{n} neighbors for {len(embeddings)} posts...')
    scores, indices = index.search(embeddings, n + 1)
    # Drop the first result (self-match, always score ~1.0)
    return scores[:, 1:], indices[:, 1:]


def write_neighbors(db_path, ids, titles, subreddits, scores, indices):
    conn = sqlite3.connect(db_path)
    conn.execute(NEIGHBORS_SCHEMA)
    conn.execute("DELETE FROM corpus_neighbors")  # clean slate

    rows = []
    for i, post_id in enumerate(ids):
        neighbor_idx = indices[i]
        rows.append((
            post_id,
            json.dumps([titles[j] for j in neighbor_idx]),
            json.dumps([subreddits[j] for j in neighbor_idx]),
            json.dumps([round(float(scores[i][k]), 4) for k in range(len(neighbor_idx))]),
        ))

    conn.executemany(
        "INSERT OR REPLACE INTO corpus_neighbors "
        "(post_id, neighbor_titles, neighbor_subreddits, similarity_scores) "
        "VALUES (?, ?, ?, ?)",
        rows
    )
    conn.commit()
    conn.close()
    print(f'wrote {len(rows)} rows to corpus_neighbors in {db_path}')


def main():
    parser = argparse.ArgumentParser(description='Build FAISS embeddings + neighbor table for UNIT-7 corpus')
    parser.add_argument('--corpus', default=DEFAULT_CORPUS,
                        help=f'Corpus parquet path (default: {DEFAULT_CORPUS})')
    parser.add_argument('--db', default=DEFAULT_DB,
                        help=f'SQLite path (default: {DEFAULT_DB})')
    parser.add_argument('--index-out', default=DEFAULT_INDEX,
                        help=f'FAISS index output path (default: {DEFAULT_INDEX})')
    parser.add_argument('--batch-size', type=int, default=256,
                        help='Embedding batch size (default: 256, increase for GPU)')
    args = parser.parse_args()

    # Load corpus with Spark
    print(f'loading corpus from {args.corpus}...')
    spark = SparkSession.builder \
        .appName('unit7_build_embeddings') \
        .master('local[*]') \
        .getOrCreate()
    spark.sparkContext.setLogLevel('WARN')

    sdf = spark.read.parquet(args.corpus).dropna(subset=['title'])
    df = sdf.select('id', 'title', 'subreddit').toPandas().reset_index(drop=True)
    print(f'{len(df)} posts loaded')

    ids        = df['id'].tolist()
    titles     = df['title'].tolist()
    subreddits = df['subreddit'].tolist()

    # Embed
    print(f'loading model: {MODEL_NAME}')
    model = SentenceTransformer(MODEL_NAME)
    embeddings = embed(titles, model, args.batch_size)

    # Build FAISS index
    index = build_index(embeddings)

    # Save index
    index_path = Path(args.index_out)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(index_path))
    print(f'faiss index saved to {index_path}')

    # Search neighbors
    scores, indices = search_neighbors(index, embeddings, N_NEIGHBORS)

    # Write to SQLite (bot runtime)
    write_neighbors(args.db, ids, titles, subreddits, scores, indices)

    # Write neighbors as Parquet with Spark (Databricks analytics)
    neighbors_path = Path(args.corpus).parent / 'corpus_neighbors'
    neighbor_schema = StructType([
        StructField('post_id',             StringType(), True),
        StructField('neighbor_titles',     StringType(), True),
        StructField('neighbor_subreddits', StringType(), True),
        StructField('similarity_scores',   StringType(), True),
    ])
    neighbor_rows = [
        (
            ids[i],
            json.dumps([titles[j] for j in indices[i]]),
            json.dumps([subreddits[j] for j in indices[i]]),
            json.dumps([round(float(scores[i][k]), 4) for k in range(len(indices[i]))]),
        )
        for i in range(len(ids))
    ]
    sdf_neighbors = spark.createDataFrame(neighbor_rows, schema=neighbor_schema)
    sdf_neighbors.write.mode('overwrite').parquet(str(neighbors_path))
    print(f'neighbors parquet written: {neighbors_path}/')
    spark.stop()

    # Sanity check — print a few examples
    print()
    print('-- sample neighbors -------------------------')
    for sample_i in [0, len(ids) // 4, len(ids) // 2]:
        print(f'\n  post: "{titles[sample_i]}" (r/{subreddits[sample_i]})')
        for rank, j in enumerate(indices[sample_i], 1):
            print(f'    {rank}. [{scores[sample_i][rank-1]:.3f}] "{titles[j]}" (r/{subreddits[j]})')

    print()
    print('done.')


if __name__ == '__main__':
    main()
