# AI Assistance Log

Records material AI assistance: what was asked, what came back, and what was **accepted, revised, or rejected**, with how it was checked. The final project guideline requires this record.

**Tools used:** Claude (Claude Code desktop app) for planning, research, drafting, and scaffolding.

| # | Date | Task | AI output | Decision | How I validated it |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | Turn the A2 feedback and final guideline into a plan | Section-by-section plan mapping each feedback item to a fix | **Accepted** | Checked each feedback bullet and each guideline deliverable has a plan row |
| 2 | 2026-12-02 | Choose how to calculate the confidence score | Three options: weighted formula, fuzzy match only, AI self-rating | **Accepted weighted formula; rejected AI self-rating** | Self-rated AI confidence is unreliable and can't be tested. AI noted the R term is still self-reported, so I limited it to 30% weight |
| 3 | 2026-12-02 | Handwritten / non-Latin scope | Recommended keeping it as Must and building it | **Rejected recommendation** — split into Must (printed) / Should (handwritten) | Keeps the Must set achievable and directly fixes the contradiction the instructor flagged |
| 4 | 2026-12-02 | Find named sources for the problem claims | Web research: arXiv study, vendor comparison, ACM paper, competitor pages | **Revised** — vendor comparison relabeled as "comparison," not "independent review"; ACM paper marked unverified | Read the arXiv paper's numbers; ACM page blocked automated access, so I must check it myself before citing |
| 5 | 2026-12-02 | User discovery method | Interview script + survey | **Revised** — switched to survey + written interviews | Fits my schedule while still meeting "discovery with a real user" |
| 6 | 2026-12-02 | Repository scaffold | README, LICENSE, CONTRIBUTING, SECURITY, FastAPI health endpoint + tests, CI | *Pending my review* | `pytest` passes locally |
| 7 | 2026-12-02 | Slice 1: Gateway contract, routing, retry loop, React screens | Backend endpoints + 27 tests; frontend 5 screens + 6 tests; walkthrough screenshots | *Pending my review* | All tests pass; clicked through all 4 paths at phone size. **To review:** `routing.py` (threshold + retry logic, §8.4 item a) and the disclaimer/origin rendering in `ResultCard.jsx` (§8.4 item e) |
| 8 | 2026-12-02 | Spotted design conflicts while implementing | Low-confidence handling (A2 §7.3 vs NFR-06) and undefined retry counting | **Accepted as CL-06, CL-07** | Checked against A2 text; both now have tests |
| 9 | 2026-12-02 | Dish descriptions in `data/dishes.json` | AI-drafted plain-language descriptions for 4 dishes, linked to Wikipedia | *Pending my review* | **To do:** read each against its source; reword in my own words |
| 10 | 2026-12-04 | Slice 2: photo reading | `vision.py` (Claude vision + JSON output + fallbacks), photo endpoint, 21 backend + 4 UI tests, phone-side resize | *Pending my review* | All tests pass; live walkthrough with real API. **To review:** the reading prompt in `vision.py` |
| 11 | 2026-12-04 | Synthetic test set | Generator rendered the Thai sample wrong (vowel marks became dotted circles), twice | **Revised** — switched to ลาบ, which has no combining marks; limitation documented in the script | Visually checked a contact sheet of the generated images before running the eval |
| 12 | 2026-12-04 | Photo-reading evaluation | 100% on 17 synthetic images, including 2 negatives | **Accepted with caveat** — synthetic set is a best case; real phone photos still needed | Raw per-image CSV saved in `docs/validation-runs/` |
| 13 | 2026-12-04 | Labels + eval for my 10 real menu photos | Drafted `labels.csv` by reading each photo; made scoring ignore capitalization | **Accepted after my check**; I chose to relabel `zips.jpg` (multi-dish photo) to the dish Venu picked | I checked each label against the photo. Both runs kept (87.1% before relabel, 98.2% after) so the change is visible |
| 14 | 2026-12-04 | Slice 3: fuzzy matching + confidence formula | `knowledge_base.py` matcher, `test_matching.py` (33 tests), 51-dish KB with AI-drafted descriptions | *Pending my review* | All 81 backend tests pass; live check at phone size. Tests caught a real bug: punctuation removal split Thai words ("ผัดไทย" → "ผ ดไทย"); fixed. **To review:** the two CL-12 rules and the 51 descriptions |
| 15 | 2026-12-04 | FR-04 dish-matching test set | 80 labeled inputs + offline eval script | **Accepted; tuning on it rejected** | Set written before running. 2 confident-wrong results reported, not fixed against the test set |

> Add a row whenever AI produces code, tests, or text you keep, change, or throw away. The *rejected* and *revised* rows are the most valuable evidence.
