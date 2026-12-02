# Venu

**Point your phone at a dish name you don't recognize and get a real photo, a plain-language description, and an honest label saying how sure the app is.**

Venu is a mobile web app for diners facing unfamiliar, stylized, or foreign-language menu items. It reads the dish name from a photo (or typed text), translates it if needed, matches it against a dish knowledge base, and returns a reviewable result. When it isn't confident, it asks the diner to clarify instead of guessing. After two failed tries, it suggests asking the restaurant staff.

> **Status:** 🚧 In development — CEN 4010 Final Project (Fall 2026). Sections marked *TBD* are filled in as each prototype slice lands.

---

## Table of contents
- [Problem](#problem)
- [What the prototype does](#what-the-prototype-does)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Setup](#setup)
- [Configuration](#configuration)
- [Run](#run)
- [Test](#test)
- [Sample data](#sample-data)
- [Known limitations](#known-limitations)
- [Project documentation](#project-documentation)
- [AI assistance](#ai-assistance)
- [Contributing](#contributing)
- [License](#license)

---

## Problem
Diners regularly meet menu items they can't picture: chef-stylized names, regional dishes, or text in a language they don't read. Today they ask a busy server, type the name into a search engine, use a literal translator that doesn't explain the dish, or fall back to something familiar. Venu gives a fast, source-traceable answer and is honest about how sure it is.

**Primary users:** English-speaking international travelers and domestic diners at ethnic or chef-driven restaurants.

## What the prototype does
Bounded end-to-end slice:

```
photo / typed name → read text → translate (if needed) → match dish → confidence gate (70%)
      → ≥ 70%: real photo + AI description + disclaimer → diner Accepts / Rejects
      → < 70%: clarify (retake / rephrase / type) → max 2 retries → "Ask your server" fallback
```

| Path | Demonstrated |
|---|---|
| Confident match → accept | *TBD* |
| Low confidence → clarify → resolved | *TBD* |
| Diner rejects result → retry | *TBD* |
| Unresolvable dish → fallback to staff | *TBD* |

**Out of scope:** multiple dishes per photo, allergen checking, placing orders (Venu is advisory only).

## Architecture
Venu follows the course's **Document Intelligence Agentic AI Pipeline**, with a **Policy Engine** (the confidence gate) borrowed from the Decision Intelligence pipeline.

![Solution architecture](docs/images/solution_architecture.png)

See [docs/architecture.md](docs/architecture.md) for components, contracts, and the confidence formula.

## Tech stack
| Layer | Choice | Why |
|---|---|---|
| Client | React (Vite), runs in the phone browser | Deployable by link; uses the phone camera |
| Backend / API Gateway | Python 3.11+ / FastAPI | Holds all API keys server-side (NFR-04) |
| AI | Claude API (vision + text) | Reads printed, handwritten, and non-Latin text; writes descriptions |
| Dish matching | Seeded JSON knowledge base + RapidFuzz | Deterministic, testable confidence score |
| Tests | pytest (backend), Vitest (frontend) | |

## Prerequisites
- Python 3.11 or newer
- Node.js 20 or newer (frontend)
- A Claude API key ([console.anthropic.com](https://console.anthropic.com/))

## Setup
```bash
git clone <repo-url>
cd venu

# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp ../.env.example .env          # then put your own API key in backend/.env

# Frontend — TBD (slice 1)
```

## Configuration
All settings live in `backend/.env` (template: [.env.example](.env.example)).

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Claude API key (server-side only) | — |
| `VENU_MODEL` | Model for vision + descriptions | `claude-sonnet-5-5` |
| `VENU_CONFIDENCE_THRESHOLD` | FR-05 gate | `0.70` |
| `VENU_RETENTION_HOURS` | Raw input retention (NFR-01) | `24` |
| `VENU_ALLOWED_ORIGIN` | Frontend URL allowed by CORS | `http://localhost:5173` |

## Run
```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload
# API: http://localhost:8000  ·  docs: http://localhost:8000/docs  ·  health: /api/health
```
Frontend: *TBD*

## Test
```bash
cd backend
source .venv/bin/activate
pytest
```
Validation results against the requirement thresholds are in [docs/validation.md](docs/validation.md).

## Sample data
- `data/` holds the seeded dish knowledge base and labeled test sets (menu photos you took yourself or that are openly licensed).
- **Do not** commit photos with people's faces, receipts, or anything personal.
- Image sources and licenses are listed alongside each test set.

## Known limitations
*TBD — filled in from validation evidence.* Planned to be documented here:
- Handwritten and non-Latin reading is a *Should* requirement and is measured separately.
- The "read quality" part of the confidence score is the AI model's own judgment (weighted 30%).
- Descriptions are of the *typical* dish, not the specific restaurant's recipe.

## Project documentation
| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Components, interfaces, confidence formula |
| [docs/decisions.md](docs/decisions.md) | Change log: what changed since Assignment 2 and why |
| [docs/validation.md](docs/validation.md) | Test sets, results vs. thresholds, exception paths |
| [docs/ai-assistance-log.md](docs/ai-assistance-log.md) | How AI tools were used, and what was accepted, revised, or rejected |
| [docs/discovery-summary.md](docs/discovery-summary.md) | Anonymized user discovery results |

## AI assistance
AI tools helped with planning, code, tests, and documentation. Every suggestion was reviewed before use. Changes to the confidence threshold, key handling, data retention, and the AI-vs-sourced labeling always get human review. The full record is in [docs/ai-assistance-log.md](docs/ai-assistance-log.md).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
[MIT](LICENSE) © 2026 Luisa Martinez
