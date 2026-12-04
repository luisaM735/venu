"""Measure dish identification against a labeled set of names (FR-04, FR-05).

Runs locally with no AI calls, so it is free and repeatable.

For each input in data/test-sets/dish-matching/labels.csv:
  - known dish  → correct if Venu shows that dish as a likely match (C ≥ threshold)
  - not_in_kb / vague (blank expected id) → correct if Venu does NOT show a likely
    match (clarify or no match). A wrong dish shown as a likely match is the
    worst error, so it is counted separately as "confident wrong".

Usage:
  backend/.venv/bin/python scripts/eval_dish_matching.py
Writes a summary and a per-input CSV to docs/validation-runs/.
"""

import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.knowledge_base import identify, load_dishes  # noqa: E402
from app.routing import route_by_confidence  # noqa: E402

SET = ROOT / "data" / "test-sets" / "dish-matching"


def main() -> None:
    threshold = Settings(_env_file=None).confidence_threshold
    rows = list(csv.DictReader(open(SET / "labels.csv", encoding="utf-8")))
    results = []
    for row in rows:
        m = identify(row["input"])
        routed = route_by_confidence(m.confidence, threshold) if m else "no_match"
        got = m.dish.id if m else ""
        expected = row["expected_dish_id"]
        shown = routed == "result"
        if expected:
            correct = shown and got == expected
        else:
            correct = not shown
        confident_wrong = shown and got != expected
        results.append({
            **row, "got_dish_id": got, "confidence": m.confidence if m else 0.0,
            "R": m.read_quality if m else "", "M": m.name_match if m else "", "G": m.margin if m else "",
            "route": routed, "correct": correct, "confident_wrong": confident_wrong,
            "top_guess_right": bool(expected) and got == expected,
        })
        flag = "ok " if correct else "MISS"
        print(f"{flag} {row['input']:<34} expected {expected or '-':<26} got {got or '-':<26} "
              f"C={results[-1]['confidence']:<6} {routed}")

    by_cat = defaultdict(list)
    for r in results:
        by_cat[r["category"]].append(r)
    known = [r for r in results if r["expected_dish_id"]]
    unknown = [r for r in results if not r["expected_dish_id"]]

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    out = ROOT / "docs" / "validation-runs"
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"dish-matching-{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    pct = lambda xs: 100 * sum(xs) / len(xs) if xs else 0.0  # noqa: E731
    lines = [
        f"# Dish matching run {stamp}",
        "",
        f"Knowledge base: {len(load_dishes())} dishes · inputs: {len(results)} · threshold: {threshold:.2f} · "
        f"raw results: `{csv_path.name}`",
        "",
        "| Category | n | Correct | Rate |",
        "|---|---|---|---|",
    ]
    for cat, rs in by_cat.items():
        lines.append(f"| {cat} | {len(rs)} | {sum(r['correct'] for r in rs)} | {pct([r['correct'] for r in rs]):.1f}% |")
    lines += [
        "",
        f"- **FR-04 identification (known dishes shown as likely match, right dish):** "
        f"{sum(r['correct'] for r in known)}/{len(known)} = **{pct([r['correct'] for r in known]):.1f}%** (target ≥ 85%)",
        f"- Right dish as top guess, any route (incl. 'Best guess' on clarify): "
        f"{sum(r['top_guess_right'] for r in known)}/{len(known)}",
        f"- Not in KB / vague kept out of 'likely match': {sum(r['correct'] for r in unknown)}/{len(unknown)}",
        f"- **Confident wrong** (wrong dish shown as likely match): "
        f"**{sum(r['confident_wrong'] for r in results)}** of {len(results)}",
        "",
        "## Misses",
        "",
        "| Input | Expected | Got | C | Route |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        if not r["correct"]:
            lines.append(f"| {r['input']} | {r['expected_dish_id'] or '—'} | {r['got_dish_id'] or '—'} | "
                         f"{r['confidence']} | {r['route']} |")
    md_path = out / f"dish-matching-{stamp}.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\nSummary:", md_path.relative_to(ROOT))
    print("\n".join(lines[6:]))


if __name__ == "__main__":
    main()
