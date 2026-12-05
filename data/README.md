# Data

| Path | Contents | Status |
|---|---|---|
| `dishes.json` | Seeded Dish Knowledge Base (canonical name, aliases, cuisine, generic description, source) | 51 dishes, Wikipedia sources (links checked); descriptions AI-drafted, to review |
| `test-sets/photo-reading/synthetic/` | 17 generated menu images + `labels.csv` (printed Latin, non-Latin, handwriting-style fonts, 2 negatives) | ✅ from `scripts/make_synthetic_menu_photos.py` |
| `test-sets/dish-matching/` | 80 labeled dish-name inputs (exact, alias, typo, accents, native script, menu text, not in KB, vague) | ✅ for `scripts/eval_dish_matching.py` (FR-04) |
| `test-sets/translation/` | 25 dish names in 13 languages with expected source language; 22 have a cited reference meaning | ✅ for `scripts/eval_translation.py` (FR-03; accuracy checked against references, CL-16) |
| `dishes.json` → `image_file` (optional) | Pins a reviewed Wikimedia Commons file for a dish when its article's lead image is wrong | none pinned yet |
| `test-sets/photo-reading/real/` | 10 own phone photos of menus + `labels.csv` (9 printed Latin, 1 handwritten) | ✅ non-Latin photos still wanted |

**Rules:** only photos you took yourself or that are openly licensed (record the license). No faces, receipts, or personal data.
