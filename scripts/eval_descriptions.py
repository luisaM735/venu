"""Measure FR-08 / NFR-07: are the AI descriptions accurate, plain-language, and at or
below an 8th-grade reading level?

Calls the real Claude API once per dish (English), so it costs some cents per run.

Usage:
  backend/.venv/bin/python scripts/eval_descriptions.py
  backend/.venv/bin/python scripts/eval_descriptions.py --score <run.csv>

Writes docs/validation-runs/descriptions-<stamp>.{md,csv}. Reading grade (Flesch-Kincaid)
is scored automatically. In the CSV, fill `accurate_plain` with y / n for each dish:
y if every fact matches the dish's Wikipedia article and a general diner would understand
every word; n if anything is wrong, made up, or unexplained jargon.
FR-08 = y / all dishes (target ≥ 90%) AND every description at grade ≤ 8 (NFR-07).
"""

import csv
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.descriptions import ClaudeDescriber, DescriptionError  # noqa: E402
from app.knowledge_base import load_dishes  # noqa: E402

GRADE_LIMIT = 8.0


def main() -> None:
    settings = Settings(_env_file=ROOT / "backend" / ".env")
    describer = ClaudeDescriber(settings)  # no request deadline here, so slow answers are measured, not cut off
    results = []
    for dish in load_dishes():
        start = time.perf_counter()
        try:
            d, error = describer.describe(dish, "en"), ""
        except DescriptionError as e:
            d, error = None, str(e)
        seconds = round(time.perf_counter() - start, 2)
        results.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "description": d.text if d else "",
            "reading_grade": d.reading_grade if d else "",
            "grade_ok": bool(d and d.reading_grade is not None and d.reading_grade <= GRADE_LIMIT),
            "words": len(d.text.split()) if d else 0,
            "grounded_on_wikipedia": d.grounded_on_wikipedia if d else "",
            "source_url": dish.source_url or "",
            "seconds": seconds,
            "error": error,
            "accurate_plain": "" if d else "n",
        })
        r = results[-1]
        print(f"{'ok ' if r['grade_ok'] else 'GR '} {dish.name:<26} grade {r['reading_grade']!s:<5} {r['words']:>2}w {seconds}s {error}")

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    out = ROOT / "docs" / "validation-runs"
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"descriptions-{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    made = [r for r in results if r["description"]]
    grades = sorted(r["reading_grade"] for r in made)
    secs = sorted(r["seconds"] for r in results)
    lines = [
        f"# FR-08 description run — {stamp}",
        "",
        f"- Dishes: {len(results)}; description written: **{len(made)}/{len(results)}** "
        f"(grounded on Wikipedia: {sum(1 for r in made if r['grounded_on_wikipedia'])})",
        f"- Reading grade (Flesch-Kincaid, NFR-07 ≤ {GRADE_LIMIT:g}): **{sum(r['grade_ok'] for r in results)}/{len(results)} at or below**; "
        f"median {grades[len(grades) // 2]}, max {grades[-1]}" if grades else "- Reading grade: none",
        f"- Length: median {sorted(r['words'] for r in made)[len(made) // 2]} words" if made else "",
        f"- Time per description (incl. Wikipedia fetch): median {secs[len(secs) // 2]} s, "
        f"95th percentile {secs[min(len(secs) - 1, int(len(secs) * 0.95))]} s, max {secs[-1]} s",
        f"- Model: {settings.model}, effort low (`scripts/eval_descriptions.py`)",
        "",
        f"**To score accuracy:** fill `accurate_plain` (y/n) in `{csv_path.name}`, then run `--score` on it.",
        "",
        "| Dish | Description | Grade | Source |",
        "|---|---|---|---|",
    ]
    for r in results:
        text = r["description"].replace("|", "\\|") or f"*{r['error']}*"
        lines.append(f"| {r['dish_name']} | {text} | {r['reading_grade']} | [Wikipedia]({r['source_url']}) |")
    (out / f"descriptions-{stamp}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {csv_path.relative_to(ROOT)} and .md")


def score(csv_file: str) -> None:
    rows = list(csv.DictReader(open(csv_file, encoding="utf-8")))
    marks = [r["accurate_plain"].strip().lower() for r in rows]
    blank = [r["dish_name"] for r, m in zip(rows, marks) if m not in ("y", "n")]
    if blank:
        print(f"{len(blank)} dishes not marked yet: {', '.join(blank)}")
        sys.exit(1)
    yes = marks.count("y")
    pct = 100 * yes / len(rows)
    grade_ok = sum(r["grade_ok"] == "True" for r in rows)
    ok = pct >= 90 and grade_ok == len(rows)
    print(f"FR-08 accurate + plain: {yes}/{len(rows)} = {pct:.1f}% (target ≥ 90%)")
    print(f"NFR-07 reading grade ≤ {GRADE_LIMIT:g}: {grade_ok}/{len(rows)}")
    print("→ PASS" if ok else "→ FAIL")
    for r, m in zip(rows, marks):
        if m == "n" or r["grade_ok"] != "True":
            print(f"  {r['dish_name']}: mark {m}, grade {r['reading_grade']}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--score":
        score(sys.argv[2])
    else:
        main()
