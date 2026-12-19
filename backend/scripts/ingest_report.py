"""Run ingestion over a folder of PDFs and print counts (step 3 checkpoint).

Usage (from backend/):  ../.venv/bin/python -m scripts.ingest_report "../docs/Sample Resumes"

Prints file names, counts and flag types. Unusual-text excerpts are printed only with --excerpts.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from app.core.ingest import ingest_pdf


def main(folder: str, show_excerpts: bool = False) -> None:
    files = sorted(p for p in Path(folder).iterdir() if p.is_file() and not p.name.startswith("."))
    results = [ingest_pdf(p.read_bytes(), p.name) for p in files]
    readable = [r for r in results if r.readable]
    unreadable = [r for r in results if not r.readable]

    print(f"Files: {len(results)}  readable: {len(readable)}  unreadable: {len(unreadable)}")
    for r in unreadable:
        print(f"  UNREADABLE  {r.file_name}  —  {r.reason}")

    print("\nPages:", dict(sorted(Counter(r.page_count for r in results).items())))

    flagged = [r for r in results if r.unusual]
    print(f"\nFiles with unusual text: {len(flagged)}")
    for r in flagged:
        counts = Counter(u.kind for u in r.unusual)
        print(f"  {r.file_name}: {dict(counts)}  hidden chars removed: {r.hidden_chars_removed}")
        if show_excerpts:
            for u in r.unusual:
                print(f"      [{u.kind} p{u.page}] {u.excerpt[:140]!r}")

    zw = [r for r in readable if r.invisible_chars]
    print(f"\nFiles with zero-width/invisible characters (normalised away): {len(zw)}")

    kinds_per_file = [{s.kind for s in r.sections} for r in readable]
    print("\nSections detected (files containing each kind):")
    print(" ", dict(Counter(k for ks in kinds_per_file for k in ks).most_common()))
    no_exp = [r.file_name for r, ks in zip(readable, kinds_per_file) if "experience" not in ks]
    only_unlabeled = [r.file_name for r, ks in zip(readable, kinds_per_file) if ks == {"unlabeled"}]
    print(f"  no experience heading found: {len(no_exp)}")
    for name in no_exp:
        print(f"    {name}")
    print(f"  no headings at all: {len(only_unlabeled)}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(args[0] if args else "../docs/Sample Resumes", "--excerpts" in sys.argv)
