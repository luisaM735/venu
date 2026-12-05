"""Measure FR-07: does every dish in the Knowledge Base get a licensed photo that
really shows that dish?

Calls Wikimedia's free public API (no key, no cost). One run looks up all dishes.

Usage:
  backend/.venv/bin/python scripts/eval_images.py                 # run all dishes
  backend/.venv/bin/python scripts/eval_images.py --score <run.csv>

Writes docs/validation-runs/images-<stamp>.{md,csv}. Open the .md to see every photo.
In the CSV, fill `matches_dish` with y / n for each dish: y if the photo plausibly shows
that dish (A2 FR-07 wording), n if it shows something else, an ingredient only, a map,
a person, etc. Dishes with no photo are already marked n. Then run --score on the CSV.
FR-07 = y / all dishes. Target ≥ 90%.

If a photo is wrong, pin a better Commons file in data/dishes.json ("image_file") and
re-run — but report the first run too, so the fix is visible.
"""

import csv
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.images import ImageError, WikimediaImageProvider  # noqa: E402
from app.knowledge_base import load_dishes  # noqa: E402


def main() -> None:
    settings = Settings(_env_file=ROOT / "backend" / ".env")
    # A longer timeout than the app's, so a slow answer is measured instead of cut off.
    provider = WikimediaImageProvider(settings.image_user_agent, timeout=10.0)
    results = []
    for dish in load_dishes():
        start = time.perf_counter()
        try:
            image, error = provider.find(dish), ""
        except ImageError as e:
            image, error = None, str(e)
        seconds = round(time.perf_counter() - start, 2)
        results.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "status": "available" if image else ("error" if error else "no licensed photo"),
            "pinned": "yes" if dish.image_file else "",
            "image_url": image.url if image else "",
            "license": image.license if image else "",
            "author": image.author if image else "",
            "file_page": image.file_page if image else "",
            "seconds": seconds,
            "error": error,
            "matches_dish": "" if image else "n",
        })
        print(f"{'ok ' if image else '-- '} {dish.name:<28} {results[-1]['license']:<14} {seconds}s {error}")

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    out = ROOT / "docs" / "validation-runs"
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"images-{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    found = [r for r in results if r["image_url"]]
    secs = sorted(r["seconds"] for r in results)
    median = secs[len(secs) // 2]
    p95 = secs[min(len(secs) - 1, int(len(secs) * 0.95))]
    licenses: dict[str, int] = {}
    for r in found:
        licenses[r["license"]] = licenses.get(r["license"], 0) + 1

    lines = [
        f"# FR-07 image retrieval run — {stamp}",
        "",
        f"- Dishes: {len(results)}; licensed photo found: **{len(found)}/{len(results)}**",
        f"- Licenses: {', '.join(f'{k} ×{v}' for k, v in sorted(licenses.items()))}",
        f"- Uncached lookup time (2 API calls): median {median} s, 95th percentile {p95} s, max {secs[-1]} s",
        "- Source: Wikimedia Commons, via each dish's Wikipedia article (`scripts/eval_images.py`)",
        "",
        f"**To score:** fill `matches_dish` (y/n) in `{csv_path.name}`, then run `--score` on it. "
        "Dishes without a photo already count as n.",
        "",
        "| Dish | Photo | License · author |",
        "|---|---|---|",
    ]
    for r in results:
        photo = f'<img src="{r["image_url"]}" width="160">' if r["image_url"] else f"*{r['status']}*"
        credit = f"[{r['license']}]({r['file_page']}) · {r['author']}" if r["image_url"] else r["error"]
        lines.append(f"| {r['dish_name']} | {photo} | {credit} |")
    (out / f"images-{stamp}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nFound {len(found)}/{len(results)}. Wrote {csv_path.relative_to(ROOT)} and .md")


def score(csv_file: str) -> None:
    rows = list(csv.DictReader(open(csv_file, encoding="utf-8")))
    marks = [r["matches_dish"].strip().lower() for r in rows]
    blank = [r["dish_name"] for r, m in zip(rows, marks) if m not in ("y", "n")]
    if blank:
        print(f"{len(blank)} dishes not marked yet: {', '.join(blank)}")
        sys.exit(1)
    yes = marks.count("y")
    pct = 100 * yes / len(rows)
    print(f"FR-07: {yes}/{len(rows)} photos match their dish = {pct:.1f}% (target ≥ 90%) → "
          f"{'PASS' if pct >= 90 else 'FAIL'}")
    for r, m in zip(rows, marks):
        if m == "n":
            print(f"  n  {r['dish_name']}: {r['status']} {r['file_page']}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--score":
        score(sys.argv[2])
    else:
        main()
