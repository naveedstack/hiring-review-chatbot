"""Run the real pipeline (ingest → AI extraction → verify → score) on sample resumes.

Usage (from backend/):
  ../.venv/bin/python -m scripts.run_extraction --files "A.pdf" "B.pdf"     # chosen files
  ../.venv/bin/python -m scripts.run_extraction --all                        # whole folder
Options: --folder PATH, --details (print dropped quotes and adjustments per file)

Uses the real database (backend/data/app.db), so extraction results are cached for later runs.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from app.config import get_settings
from app.core import llm
from app.core.scoring import format_points
from app.db.engine import init_db, make_engine
from app.services import pipeline

SHORT = {"Yes": "Yes", "Maybe": "May", "No": "No"}
GATE = {"Met": "Met", "Unverified": "Unv", "Documented mismatch": "Mis"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default="../docs/Sample Resumes")
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--details", action="store_true")
    args = ap.parse_args()

    folder = Path(args.folder)
    paths = sorted(p for p in folder.iterdir() if p.suffix.lower() == ".pdf") if args.all else [folder / f for f in args.files]
    files = [(p.name, p.read_bytes()) for p in paths]

    settings = get_settings()
    client = llm.make_client(settings.llm_provider, settings.llm_model, settings.gemini_api_key,
                             settings.openai_api_key)
    engine = make_engine(settings.database_url)
    init_db(engine)
    print(f"Model: {client.provider}/{client.model}  prompt version: {settings.prompt_version}  files: {len(files)}")

    batch_id, ids = pipeline.create_batch_with_files(engine, files)
    started = time.monotonic()

    def progress(o):
        state = "cache" if o.from_cache else ("ok" if o.assessed else "NOT ASSESSED")
        print(f"  [{state:>12}] {o.file_name}" + (f" — {o.reason}" if o.reason else ""), flush=True)

    pipeline.process_batch(engine, batch_id, [(i, n, d) for i, (n, d) in zip(ids, files)], client,
                           settings.prompt_version, max_workers=settings.max_concurrency, on_done=progress)
    print(f"Done in {time.monotonic() - started:.0f}s. Batch {batch_id}\n")

    ranked, not_assessed, payloads = pipeline.batch_ranking(engine, batch_id)
    header = f"{'Rk':>3} {'G':>1}  {'Candidate':28} {'Inv':>9} {'AR':>8} {'ARsc':>6} {'Pay':>9} {'AP':>3} {'Deg':>3} {'XL':>3} {'Total':>7} Rev  drop/fuzzy"
    print(header)
    print("-" * len(header))
    g5_only = []
    for r in ranked:
        p = payloads[int(r.row.candidate_id)]
        inv, ar, pay = p["materials_invoicing"], p["ar_follow_through"], p["payroll"]
        v = p["verification"]
        if p["excel_gate"]["met_only_by_assumption_g5"]:
            g5_only.append((r.row.name, r.group))
        print(f"{r.rank:>3} {r.group:>1}  {r.row.name[:28]:28} "
              f"{SHORT[inv['rating']]:>3} {format_points(inv['points']):>5} "
              f"{SHORT[ar['rating']]:>3} {format_points(ar['points']):>4} "
              f"{format_points(p['ar_score']):>6} "
              f"{SHORT[pay['rating']]:>3} {format_points(pay['points']):>5} "
              f"{SHORT[p['vendor_ap']['rating']]:>3} "
              f"{GATE[p['degree_gate']['status']]:>3} {GATE[p['excel_gate']['status']]:>3} "
              f"{format_points(p['total']):>7} {'!' if p['review_reasons'] else ' ':>3}  "
              f"{len(v['dropped'])}/{v['verified_fuzzy']}")

    print(f"\nCould not be assessed: {len(not_assessed)}")
    for n in not_assessed:
        print(f"  {n.file_name} — {n.reason}")

    total_dropped = sum(len(p["verification"]["dropped"]) for p in payloads.values())
    total_verified = sum(p["verification"]["verified_exact"] + p["verification"]["verified_fuzzy"] for p in payloads.values())
    print(f"\nQuotes/literals verified: {total_verified}  dropped: {total_dropped}")
    print(f"Excel gate met ONLY because of Power Pivot or VBA/macros (assumption G5): {len(g5_only)}"
          + (f" — {g5_only}" if g5_only else ""))

    if args.details:
        for r in ranked:
            p = payloads[int(r.row.candidate_id)]
            v = p["verification"]
            if not (v["dropped"] or v["adjustments"] or v["embedded_instructions"]):
                continue
            print(f"\n=== {r.row.file_name}")
            for d in v["dropped"]:
                print(f"  DROPPED {d['field']}: {d['reason']} :: {str(d['value'])[:110]!r}")
            for a in v["adjustments"]:
                print(f"  ADJUSTED {a['field']}: {a['change']}")
            for e in v["embedded_instructions"]:
                print(f"  EMBEDDED INSTRUCTION p{e['page']}: {e['excerpt'][:110]!r}")


if __name__ == "__main__":
    main()
