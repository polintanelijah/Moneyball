"""Build the RAG index after loading the simulator's SQLite data."""

import argparse
import json
import sys
from pathlib import Path

# The API and its existing modules run with backend as their import root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from rag_index import DATABASE_PATH, STORE_PATH, build_index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DATABASE_PATH, help="Source SQLite database")
    parser.add_argument("--store", type=Path, default=STORE_PATH, help="Chroma directory")
    parser.add_argument("--year", type=int, help="Analysis season (default: current calendar year)")
    args = parser.parse_args()
    print(json.dumps(build_index(args.db, args.store, args.year), indent=2))
