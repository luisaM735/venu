# Validation Evidence

Results are recorded against the thresholds in the Solution Design Report §4. *Filled in as slices are implemented.*

## Functional requirements
| Req | Test set / method | Target | Result | Pass? |
|---|---|---|---|---|
| FR-01a | Printed photo upload set | 100% accepted | *TBD* | |
| FR-01b | Handwritten / non-Latin upload set | 100% accepted | *TBD* | |
| FR-02a | Labeled printed set, character accuracy | ≥ 95% | *TBD* | |
| FR-02b | Labeled handwritten / non-Latin set | ≥ 75% | *TBD* | |
| FR-03 | Multi-language set, reviewer-judged | ≥ 90% | *TBD* | |
| FR-04 | Labeled dish-name set | ≥ 85% correct | *TBD* | |
| FR-05 | Boundary tests at 69 / 70 / 71% and hard floor | 100% routed correctly | Routing boundaries 6/6 pass (`test_routing.py`). Formula + hard floor: *slice 3* | Partial |
| FR-06 | Poor photo → manual entry | Recovers | Typed miss → retyped → result (`test_retry_can_recover_after_a_miss`, manual walkthrough). Photo part: *slice 2* | Partial |
| FR-07 | Image match sample, human-reviewed | ≥ 90% | *TBD* | |
| FR-08 | Description sample, human-reviewed + readability | ≥ 90%, ≤ grade 8 | *TBD* | |
| FR-09 | Single-screen render | Image + description together | Card shows photo area, description, disclaimer, sources on one screen at 375 px width (screenshot `slice1-2-result.jpg`). Real images: *slice 5* | Partial |
| FR-10 | Reject → retry path | No dead end | Reject → clarify (API + UI tests, walkthrough `slice1-3`) | ✅ |
| FR-11 | Fictitious dish | Fallback shown, nothing invented | "Moonlight Dragon Bowl" ×3 → fallback, response has no dish name (`test_three_failures_reach_fallback_without_inventing_a_dish`, walkthrough `slice1-4`) | ✅ |

### Slice 1 walkthrough (2026-12-02, Chrome at 375×812, dark mode)
| Step | Observed | Screenshot |
|---|---|---|
| Open app | Input screen, "Look it up" disabled until text entered | `images/slice1-1-input.jpg` |
| Type `shakshouka` | Alias matched → Shakshuka, "Likely match — please review", 100%, "Photo unavailable", origin tag, separate disclaimer, Sources (1) | `images/slice1-2-result.jpg` |
| Tap "Not the right dish" | "Let's double-check", 2 tries left | `images/slice1-3-clarify-after-reject.jpg` |
| Type `moonlight dragon bowl` | No-match message, 1 try left | — |
| Type `dragon bowl` | "Ask your server" fallback | `images/slice1-4-fallback.jpg` |
| New lookup `Pad Thai` → "Yes, that's it" | "Confirmed by you" badge | `images/slice1-5-confirmed.jpg` |
| Browser console | No errors | — |

## Non-functional checks
| NFR | Check | Result |
|---|---|---|
| NFR-04 | No key in client code or API responses (`test_health_never_exposes_api_key`) | ✅ Health response has exactly 3 fields; frontend only calls `/api/*` |
| NFR-06 | Label never says confirmed before Accept | ✅ API test + UI test `never shows "Confirmed by you" until the diner accepts` |
| NFR-10 / NFR-13 | Origin tag shown; disclaimer is a separate block | ✅ UI test checks both |
| NFR-11 / NFR-12 | Advisory only; diner can reject at any point | ✅ No order action exists; reject always available |
| NFR-08 | 95th percentile response time ≤ 5 s | *TBD* |
| … | | |

## Exception paths
| Scenario | Expected | Observed |
|---|---|---|
| Corrupt upload | Re-prompt, no backend call | *TBD* |
| Read quality "illegible" | Ask to retake photo | *TBD* |
| Image provider down | Description-only, "photo unavailable" | *TBD* |
| AI provider down | Stored KB description, labeled | *TBD* |
