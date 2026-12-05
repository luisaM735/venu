"""Measure FR-03: language detection (scored automatically) and translation
accuracy (checked against a cited reference meaning, CL-16).

Calls the real translator, so it costs a few cents per run.

Usage:
  backend/.venv/bin/python scripts/eval_translation.py            # run the set
  backend/.venv/bin/python scripts/eval_translation.py --score <run.csv>

Writes docs/validation-runs/translation-<stamp>.{md,csv}. In the CSV, fill the
`matches_reference` column with y / n for each row that has a reference: y if
Venu's translation means the same as `reference_meaning` (wording may differ;
extra explanation is fine if it's correct). Then run --score on that CSV.
FR-03 accuracy = y / (rows with a reference). Target ≥ 90%.
"""

import csv
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.translation import ClaudeTranslator, TranslationError  # noqa: E402

SET = ROOT / "data" / "test-sets" / "translation"


def main() -> None:
    translator = ClaudeTranslator(Settings(_env_file=ROOT / "backend" / ".env"))
    rows = list(csv.DictReader(open(SET / "labels.csv", encoding="utf-8")))
    results = []
    for row in rows:
        start = time.perf_counter()
        try:
            t = translator.translate(row["input"], row["target_language"])
            got_lang, text, quality, status, error = t.source_language, t.text, t.quality or "", t.status, ""
        except TranslationError as e:
            got_lang, text, quality, status, error = "", "", "", "error", str(e)
        seconds = round(time.perf_counter() - start, 2)
        lang_ok = got_lang == row["expected_source_language"]
        results.append({**row, "detected_language": got_lang, "language_correct": lang_ok, "translation": text,
                        "quality": quality, "status": status, "seconds": seconds, "error": error,
                        "matches_reference": "" if row["reference_meaning"] else "not scored"})
        print(f"{'ok ' if lang_ok else 'LANG'} {row['input']:<34} {got_lang:<4} → {row['target_language']}: {text!r} "
              f"[{quality}] {seconds}s {error}")

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    out = ROOT / "docs" / "validation-runs"
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"translation-{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    secs = sorted(r["seconds"] for r in results)
    n_ok = sum(r["language_correct"] for r in results)
    lines = [
        f"# Translation run {stamp}",
        "",
        f"Model: `{translator._model}` · names: {len(results)} · raw results: `{csv_path.name}`",
        "",
        f"- **Source language detected correctly:** {n_ok}/{len(results)} = **{100 * n_ok / len(results):.1f}%**",
        f"- Time per call: median {secs[len(secs) // 2]} s, max {secs[-1]} s",
        f"- **Translation accuracy:** *to check* — compare each translation with its reference, fill "
        f"`matches_reference` (y/n) in `{csv_path.name}`, then run `--score` on it. "
        f"{sum(1 for r in results if r['reference_meaning'])} rows have a reference.",
        "",
        "| Input | Lang (expected → detected) | Venu's translation | Reference meaning | Source |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        mark = "" if r["language_correct"] else " ❌"
        src = f"[link]({r['reference_url']})" if r["reference_url"] else "not scored"
        lines.append(f"| {r['input']} | {r['expected_source_language']} → {r['detected_language']}{mark} | "
                     f"{r['translation']} | {r['reference_meaning'] or '—'} | {src} |")
    md_path = out / f"translation-{stamp}.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\nSummary:", md_path.relative_to(ROOT))
    print("\n".join(lines[4:6]))


def score(csv_file: str) -> None:
    rows = list(csv.DictReader(open(csv_file, encoding="utf-8")))
    scored = [r for r in rows if r["reference_meaning"]]
    marked = [r for r in scored if r["matches_reference"].strip().lower() in ("y", "n")]
    yes = sum(r["matches_reference"].strip().lower() == "y" for r in marked)
    if len(marked) < len(scored):
        # No PASS/FAIL until every row is marked, so a partial score can't be mistaken for the result.
        missing = [r["input"] for r in scored if r not in marked]
        print(f"{len(missing)} rows with a reference are not marked y/n yet: {', '.join(missing)}")
        print(f"So far: {yes}/{len(marked)} marked rows are y. Mark the rest, then run --score again.")
        sys.exit(1)
    if marked:
        pct = 100 * yes / len(marked)
        print(f"FR-03 translation accuracy: {yes}/{len(marked)} = {pct:.1f}% (target ≥ 90%) "
              f"→ {'PASS' if pct >= 90 else 'FAIL'}")
        for r in marked:
            if r["matches_reference"].strip().lower() == "n":
                print(f"  n: {r['input']} → {r['translation']!r} (reference: {r['reference_meaning']})")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--score":
        score(sys.argv[2])
    else:
        main()
