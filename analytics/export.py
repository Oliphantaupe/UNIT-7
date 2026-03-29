"""
SQLite → Parquet export for Databricks ingestion.

Usage:
    python analytics/export.py [--output-dir data/parquet]

Writes three Parquet files:
    posts.parquet
    observations.parquet
    seen_ids.parquet

These are the input for analytics/notebook_poc.ipynb on Databricks CE.
Upload the files to Databricks DBFS or attach them to a cluster manually.
"""
import argparse
import os
import sqlite3
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    raise SystemExit("pandas is required: pip install pandas pyarrow")


DB_PATH = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')


def export(output_dir: Path):
    if not Path(DB_PATH).exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}. Run the bot first.")

    output_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    tables = {
        'posts': "SELECT * FROM posts",
        'observations': "SELECT * FROM observations",
        'seen_ids': "SELECT * FROM seen_ids",
    }

    for name, query in tables.items():
        df = pd.read_sql_query(query, conn)
        out_path = output_dir / f"{name}.parquet"
        df.to_parquet(out_path, index=False)
        print(f"  {name}: {len(df)} rows -> {out_path}")

    conn.close()
    print(f"Export complete. Upload files in {output_dir}/ to Databricks DBFS (dbfs:/FileStore/unit7/).")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Export UNIT-7 SQLite to Parquet')
    parser.add_argument('--output-dir', default='data/parquet', help='Output directory')
    args = parser.parse_args()
    export(Path(args.output_dir))
