# Architecture

## Canonical pattern
Venu is a **Document Intelligence Agentic AI Pipeline** (CEN 4010 canonical architecture #1). It adds a **Policy Engine** from the Decision Intelligence pipeline (#4).

| Canonical element | Venu component | Code location |
|---|---|---|
| API / CLI Ingestion | Mobile web client + API Gateway | `frontend/`, `backend/app/main.py` |
| Document Store | Session & Privacy Manager (short-lived input store) | *TBD* |
| GenAI Extraction Service | OCR (Claude vision) → Translation → Dish Identification | *TBD* |
| Knowledge / Fact Store | Dish Knowledge Base | `data/` |
| Policy Engine | Confidence & Routing Engine (70% gate) | *TBD* |
| GenAI Report Service | Description Generation + Result Composer | *TBD* |
| Human Review Workbench | Result screen: Accept / Reject / Retry / Type it | `frontend/` |
| Authorized Decision Maker | The diner; restaurant staff on fallback | — |

![Solution architecture](images/solution_architecture.png)

## Confidence score (FR-05)

```
C = 0.3 × R  +  0.5 × M  +  0.2 × G
```

| Part | Meaning | How it's measured |
|---|---|---|
| R | Read quality | Typed = 1.0. Photo: model labels the name *clear* 1.0 / *partly legible* 0.6 / *illegible* 0.2 |
| M | Name match | Best RapidFuzz score against canonical names + aliases, ÷ 100 |
| G | Match margin | min(1, (best − second best) / 15) |

- **Hard floor:** M < 0.60 → C = 0 (no match), whatever R and G are.
- **Routing:** C ≥ threshold (default 0.70) → "Likely match — please review"; otherwise → clarification.
- **Retry limit:** 2. After that → fallback: "Ask your server."

## Review-status labels (NFR-06)
| Condition | Label |
|---|---|
| C ≥ 70%, not yet reviewed | Likely match — please review |
| C < 70% | Best guess — please confirm |
| Diner tapped Accept | Confirmed by you |

## Allowed interactions (NFR-03, NFR-04)
The browser talks **only** to the API Gateway. Only the backend calls the Claude API and the image provider. No key ever reaches the client.
