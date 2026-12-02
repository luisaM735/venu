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
| FR-05 | Boundary tests at 69 / 70 / 71% and hard floor | 100% routed correctly | *TBD* | |
| FR-06 | Poor photo → manual entry | Recovers | *TBD* | |
| FR-07 | Image match sample, human-reviewed | ≥ 90% | *TBD* | |
| FR-08 | Description sample, human-reviewed + readability | ≥ 90%, ≤ grade 8 | *TBD* | |
| FR-09 | Single-screen render | Image + description together | *TBD* | |
| FR-10 | Reject → retry path | No dead end | *TBD* | |
| FR-11 | Fictitious dish | Fallback shown, nothing invented | *TBD* | |

## Non-functional checks
| NFR | Check | Result |
|---|---|---|
| NFR-04 | No key in client code or API responses (`test_health_never_exposes_api_key`) | *TBD* |
| NFR-08 | 95th percentile response time ≤ 5 s | *TBD* |
| … | | |

## Exception paths
| Scenario | Expected | Observed |
|---|---|---|
| Corrupt upload | Re-prompt, no backend call | *TBD* |
| Read quality "illegible" | Ask to retake photo | *TBD* |
| Image provider down | Description-only, "photo unavailable" | *TBD* |
| AI provider down | Stored KB description, labeled | *TBD* |
