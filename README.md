# Venu

**Point your phone at a dish name you don't recognize and get a real photo, a plain-language description, and an honest label saying how sure the app is.**

**Live demo:** https://venu-qgim.onrender.com (free hosting: after 15 idle minutes the first visit takes about a minute to wake up)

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
- [Deploy](#deploy)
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
| Path | Typed | Photo |
|---|---|---|
| Confident match → accept | ✅ Slice 1 | ✅ Slice 2 |
| Unclear input → clarify → resolved | ✅ Slice 1 | ✅ Slice 2 (unreadable photo → retake or type) |
| Diner rejects result → retry | ✅ Slice 1 | ✅ |
| Unresolvable dish → fallback to staff | ✅ Slice 1 | ✅ Slice 2 |

> **Current limits:** 51-dish knowledge base with fuzzy matching (slice 3); the menu name is translated into the diner's language (slice 4). Dish photos come from Wikimedia Commons with author and license shown (slice 5); 1 of 51 dishes has no freely licensed photo. AI descriptions are written from each dish's Wikipedia article in the diner's language (slice 6); the disclaimer and app labels are English only.

<p align="center">
  <img src="docs/images/slice2-2-photo-result.jpg" width="200" alt="Result from a menu photo">
  <img src="docs/images/slice2-3-unreadable-photo.jpg" width="200" alt="Unreadable photo: retake or type">
  <img src="docs/images/slice1-3-clarify-after-reject.jpg" width="200" alt="Clarification after reject">
  <img src="docs/images/slice1-4-fallback.jpg" width="200" alt="Fallback to staff">
</p>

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
                                 # (typed lookup works without a key; photos need one)

# Frontend
cd ../frontend
npm install
```

## Configuration
All settings live in `backend/.env` (template: [.env.example](.env.example)).

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Claude API key (server-side only) | — |
| `VENU_MODEL` | Model for vision + descriptions | `claude-opus-5-5` |
| `VENU_CONFIDENCE_THRESHOLD` | FR-05 gate | `0.70` |
| `VENU_RETENTION_HOURS` | Raw input retention (NFR-01) | `24` |
| `VENU_RETENTION_CHECK_MINUTES` | How often the deletion job runs (NFR-01) | `10` |
| `VENU_RESPONSE_BUDGET_SECONDS` | Deadline for optional parts of a result (NFR-08) | `4.5` |
| `VENU_RATE_LIMIT_PER_10_MIN` | Lookups per visitor per 10 minutes; `0` = off | `30` |
| `VENU_FRONTEND_DIST` | Production: built app to serve next to the API | unset |
| `VENU_ALLOWED_ORIGIN` | Frontend URL allowed by CORS (local dev) | `http://localhost:5173` |

## Run
Use two terminals.

```bash
# Terminal 1 — backend
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload
# API: http://localhost:8000  ·  interactive docs: http://localhost:8000/docs
```

```bash
# Terminal 2 — frontend
cd frontend
npm run dev
# open http://localhost:5173
```

**On your phone:** connect to the same Wi-Fi and open `http://<your-computer's-IP>:5173`. On a Mac, `ipconfig getifaddr en0` shows the IP.

**Demo script:**
| Try | Expected |
|---|---|
| 📷 Photo of a menu showing *Coq au vin*, *Pad Thai*, *Shakshuka*, or *Pupusa* | "From your photo, Venu clearly read: …" + result |
| 📷 Blurry photo or one with no dish name | "Retake photo", 2 tries left |
| `Pad Thai` → **Yes, that's it** | Result card, then "Confirmed by you" |
| `shakshouka` (alias) | Result for Shakshuka |
| `Coq au vin` → **Not the right dish** | "Let's double-check", 2 tries left |
| `moonlight dragon bowl` three times | Clarify (2 left) → clarify (1 left) → "Ask your server" |

## Deploy
Venu deploys as one Docker service on [Render](https://render.com) (free plan): the API and the phone app share one HTTPS address.

1. In the [Claude Console](https://console.anthropic.com), set a monthly **spending limit** on the API key you'll use.
2. Sign in to Render with GitHub and choose **New → Blueprint**, then pick this repository. Render reads [`render.yaml`](render.yaml).
3. When asked, paste the API key as `ANTHROPIC_API_KEY`. It stays in Render's dashboard, never in the repo or image.
4. Wait for the build (a few minutes), then open the `https://venu-….onrender.com` link on your phone.

**Run the production setup locally without Docker:**
```bash
cd frontend && npm run build && cd ../backend
VENU_FRONTEND_DIST="$PWD/../frontend/dist" .venv/bin/uvicorn app.main:app --port 8000 --no-access-log
# open http://localhost:8000
```

The free plan sleeps after 15 minutes without visitors; the first visit after that takes about a minute.

## Test
```bash
cd backend && source .venv/bin/activate && pytest     # 162 tests, no API or network calls
cd frontend && npm test                               # 18 tests
```

**AI descriptions (FR-08; calls the Claude API once per dish, well under $1 per run):**
```bash
backend/.venv/bin/python scripts/eval_descriptions.py
backend/.venv/bin/python scripts/eval_descriptions.py --score docs/validation-runs/descriptions-<stamp>.csv
```

**Dish photos (FR-07; free Wikimedia API, no key):**
```bash
backend/.venv/bin/python scripts/eval_images.py                       # look up all dishes, write a review page
backend/.venv/bin/python scripts/eval_images.py --score docs/validation-runs/images-<stamp>.csv
```

**Photo-reading accuracy (calls the Claude API, a few cents per run):**
```bash
backend/.venv/bin/python scripts/make_synthetic_menu_photos.py       # regenerate the synthetic set (macOS fonts)
backend/.venv/bin/python scripts/eval_photo_reading.py data/test-sets/photo-reading/synthetic
```
Each run saves a summary and per-photo CSV in [docs/validation-runs/](docs/validation-runs/).
Validation results against the requirement thresholds are in [docs/validation.md](docs/validation.md).

## Sample data
- `data/` holds the seeded dish knowledge base and labeled test sets (menu photos you took yourself or that are openly licensed).
- `data/test-sets/photo-reading/<set>/labels.csv` lists each photo with the expected dish name and category. Leave `expected_text` empty for photos with no readable dish.
- **Do not** commit photos with people's faces, receipts, or anything personal.
- Image sources and licenses are listed alongside each test set.

## Known limitations
*TBD — filled in from validation evidence.* Planned to be documented here:
- Handwritten and non-Latin reading is a *Should* requirement and is measured separately.
- The "read quality" part of the confidence score is the AI model's own judgment (weighted 30%).
- Descriptions and photos are of the *typical* dish, not the specific restaurant's recipe.
- Dish photos are loaded from Wikimedia, which sees the diner's IP address like any website image.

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
