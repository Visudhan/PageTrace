"""CLI to rebuild the Chroma index from local Phase 2 documents.

Usage:
    .venv\Scripts\python.exe -m backend.rebuild_index
"""

from __future__ import annotations

import logging

from backend import retrieval

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def main() -> int:
    try:
        summary = retrieval.rebuild_index()
    except Exception as exc:
        print(f"Rebuild failed; previous index preserved: {exc}")
        return 1
    print(
        f"Rebuild complete: collection={summary['collection']} "
        f"documents={summary['documents']} chunks={summary['chunks']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
