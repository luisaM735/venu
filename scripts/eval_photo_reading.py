"""Measure photo-reading accuracy against a labeled test set (FR-02a / FR-02b).

For each image in <set>/labels.csv, calls the same ClaudePhotoReader the app
uses and compares the result with the expected dish name.

Metrics per category:
  - character accuracy = 1 - edit distance / length of expected text
    (Unicode-normalized, case and spacing kept as written; this is the
    FR-02 measure: >= 95% printed, >= 75% handwritten/non-Latin)
  - exact match (case-insensitive)
  - legibility labels the model gave
  - response time per photo (feeds NFR-08)
  - negative cases: scored 100% only if Venu would ask for a retake
    (no text, or legibility "illegible") instead of guessing

This calls the Claude API: about 15 photos costs a few cents.

Run from the repo root:
    backend/.venv/bin/python scripts/eval_photo_reading.py data/test-sets/photo-reading/synthetic
"""

import csv
import statistics
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from rapidfuzz.distance import Levenshtein  # noqa: E402

from app.config import Settings  # noqa: E402
from app.vision import ClaudePhotoReader, PhotoReadError, sniff_media_type  # noqa: E402

TARGETS = {"negative": 1.0, "negative_blurred": 1.0, "printed_latin": 0.95, "printed_non_latin": 0.75, "handwriting_style": 0.75, "handwritten": 0.75}


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def char_accuracy(expected: str, got: str) -> float:
    e, g = normalize(expected).casefold(), normalize(got).casefold()
    if not e:
        return 1.0 if not g else 0.0
    return max(0.0, 1 - Levenshtein.distance(e, g) / len(e))


def main(set_dir: str) -> None:
    folder = (ROOT / set_dir).resolve()
    rows = list(csv.DictReader(open(folder / "labels.csv", encoding="utf-8")))
    settings = Settings(_env_file=ROOT / "backend" / ".env")
    reader = ClaudePhotoReader(settings)

    results = []
    for row in rows:
        data = (folder / row["file"]).read_bytes()
        start = time.perf_counter()
        try:
            r = reader.read(data, sniff_media_type(data))
            got, legibility, error = r.text, r.legibility, ""
        except PhotoReadError as e:
            got, legibility, error = "", "", str(e)
        seconds = time.perf_counter() - start
        if row["category"].startswith("negative"):
            # Correct = Venu would ask to retake (nothing usable), never a guessed name
            acc = 1.0 if (not got.strip() or legibility == "illegible") else 0.0
        else:
            acc = char_accuracy(row["expected_text"], got)
        exact = normalize(got).casefold() == normalize(row["expected_text"]).casefold()
        results.append({**row, "got": got, "legibility": legibility, "char_accuracy": round(acc, 3),
                        "exact": exact, "seconds": round(seconds, 2), "error": error})
        print(f"{row['file']:<18} expected {row['expected_text']!r:<18} got {got!r:<18} "
              f"acc {acc:.2f}  {legibility:<15} {seconds:.1f}s {error}")

    by_cat = defaultdict(list)
    for r in results:
        by_cat[r["category"]].append(r)

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    out_dir = ROOT / "docs" / "validation-runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"photo-reading-{folder.name}-{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    times = [r["seconds"] for r in results]
    lines = [
        f"# Photo reading run — {folder.name} set — {stamp}",
        "",
        f"Model: `{settings.model}` · photos: {len(results)} · raw results: `{csv_path.name}`",
        "",
        "| Category | n | Mean char accuracy | Target | Meets target | Exact matches |",
        "|---|---|---|---|---|---|",
    ]
    for cat, items in by_cat.items():
        mean = statistics.mean(r["char_accuracy"] for r in items)
        target = TARGETS.get(cat)
        meets = "—" if target is None else ("✅" if mean >= target else "❌")
        exact = sum(r["exact"] for r in items)
        lines.append(f"| {cat} | {len(items)} | {mean:.1%} | {target:.0%} | {meets} | {exact}/{len(items)} |")
    p95 = sorted(times)[max(0, round(0.95 * len(times)) - 1)]
    lines += [
        "",
        f"Response time per photo: median {statistics.median(times):.1f}s, 95th percentile {p95:.1f}s, max {max(times):.1f}s.",
        "",
        "| File | Expected | Read | Char accuracy | Legibility | Seconds |",
        "|---|---|---|---|---|---|",
    ]
    lines += [f"| {r['file']} | {r['expected_text']} | {r['got'] or '—'} | {r['char_accuracy']:.0%} | "
              f"{r['legibility'] or r['error']} | {r['seconds']} |" for r in results]
    md_path = out_dir / f"photo-reading-{folder.name}-{stamp}.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSummary: {md_path.relative_to(ROOT)}")
    print("\n".join(lines[4:4 + len(by_cat) + 2]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/test-sets/photo-reading/synthetic")
