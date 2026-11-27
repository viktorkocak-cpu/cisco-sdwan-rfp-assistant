"""Build the search index from the PDFs in data/. Run once, and again whenever you add PDFs.

    python ingest.py
"""

from rag import build_index

if __name__ == "__main__":
    count = build_index()
    print(f"Done. Index with {count} chunks saved to index/.")
