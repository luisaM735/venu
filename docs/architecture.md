# Architecture

## Canonical pattern
Venu is a **Document Intelligence Agentic AI Pipeline** (CEN 4010 canonical architecture #1). It adds a **Policy Engine** from the Decision Intelligence pipeline (#4).

| Canonical element | Venu component | Code location |
|---|---|---|
| API / CLI Ingestion | Mobile web client + API Gateway | `frontend/src/api.js`, `backend/app/main.py` |
| Document Store | Session & Privacy Manager (short-lived input store) | `backend/app/sessions.py` (slice 1: retry counter only) |
| GenAI Extraction Service | OCR (Claude vision) → Translation → Dish Identification | `backend/app/vision.py` (photo reading), `backend/app/translation.py` (language detection + translation), `backend/app/knowledge_base.py` `identify()` (fuzzy match + confidence formula) |
| Knowledge / Fact Store | Dish Knowledge Base | `data/dishes.json` |
| Policy Engine | Confidence & Routing Engine (70% gate) | `backend/app/routing.py` |
| GenAI Report Service | Description Generation + Result Composer | `backend/app/main.py` `identify_dish()` (slice 1: KB description) |
| Human Review Workbench | Result screen: Accept / Reject / Retry / Type it | `frontend/src/components/` |
| Authorized Decision Maker | The diner; restaurant staff on fallback | — |

## Gateway contract
Defined in `backend/app/schemas.py`; live docs at `http://localhost:8000/docs`.

| Endpoint | Request | Response `outcome` |
|---|---|---|
| `POST /api/identify` | `session_id`, `input_type` (`text`), `text`, `language` (diner's language) | `result` · `clarify` · `fallback`; `result`/`clarify` include `translation` |
| `POST /api/identify-photo` | multipart: `session_id`, `photo`, `language` | `result` · `clarify` (incl. `unreadable_photo`) · `fallback`; 400/413/415 bad file, 503 reading unavailable |
| `POST /api/feedback` | `session_id`, `result_id`, `verdict` (`accept`/`reject`) | `confirmed` · `clarify` · `fallback` |
| `GET /api/health` | — | `status`, `version`, `ai_configured` |

One `session_id` = one dish lookup. Accepting or reaching the fallback closes the session (`409` if reused).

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
- **M in detail** (`knowledge_base.name_similarity`): text is lowercased, punctuation removed, and accents stripped from Latin text only (Thai, Greek, etc. keep their marks). M is the higher of RapidFuzz `ratio` and `token_sort_ratio` against each name and alias. Two rules handle menu wording (CL-12):
  - input contains every word of a dish name plus extra words ("Toko Tonkotsu Ramen") → at least 0.90;
  - input is only part of a longer name ("chicken" vs "chicken mole") → capped at 0.60, so a vague word can't win on match alone.
- **G:** the second-best score comes from a *different* dish, so aliases of the same dish don't lower the margin.
- Every result carries `confidence_breakdown` {R, M, G} so a score can be audited.
- **Routing:** C ≥ threshold (default 0.70) → "Likely match — please review"; otherwise → clarification.
- **Retry limit:** 2. After that → fallback: "Ask your server."

## Review-status labels (NFR-06)
| Condition | Label |
|---|---|
| C ≥ 70%, not yet reviewed | Likely match — please review |
| C < 70% | Best guess — please confirm |
| Diner tapped Accept | Confirmed by you |

## Translation Service (FR-03)
`translation.py` asks Claude for the dish name's source language (ISO 639-1), its meaning in the diner's language, and a quality rating (high / medium / low), using a fixed JSON output format.

- **Skipped** when the photo reading already says the name is in the diner's language.
- **Matching:** the name is matched as written *and* as translated; the better match wins (`confidence_breakdown.matched_on`).
- **Fallback (A2 §7.4):** each translation is cached in memory (up to 500, per target language). If the provider is down, a cached translation is reused (`status: cached`); with none cached, the name is passed on untranslated and flagged (`status: unavailable`). The dish can still be identified either way.
- The diner sees the translation labeled **"AI translation"** (plus "may be inexact" for medium/low quality), and the result's sources credit the AI translation (NFR-05, NFR-10).
- The diner's language is picked on the phone and remembered in the browser. The app's own buttons and labels are still English only.

## Image Retrieval Service (FR-07, FR-09)
`images.py` finds one real photo of the identified dish on **Wikimedia Commons**, through the Wikipedia article the dish already links to in the Knowledge Base (CL-17).

- **Which photo:** the article's lead image, unless the dish pins a reviewed file with `"image_file"` in `data/dishes.json`.
- **License rules:** shown only if the file is on Commons (not a Wikipedia-only "fair use" upload), Commons doesn't mark it non-free, and its license is public domain, CC0, CC BY, or CC BY-SA. Anything else (NC, ND, other licenses) → no photo.
- **Credit (NFR-05):** the response carries the author, license, license link, and the photo's Commons page; the card shows "Photo: author, license, via Wikimedia Commons", and the photo is added to the result's sources.
- **Only after the threshold:** clarify results never trigger a lookup (A2 §7.3).
- **Fallback (A2 §7.4):** 2 s timeout. Provider slow or down, or no licensed photo → `image_status: unavailable`, and the card shows "Photo unavailable" with the description. If the phone can't load the photo, it shows the same box.
- **Cache:** one lookup per dish per server run (up to 500 dishes); "no licensed photo" is cached too, provider errors are not.
- **What's sent:** only the article title. Requests name the app and its public repository, as Wikimedia's User-Agent policy requires. The phone loads the photo directly from Wikimedia (no referrer sent), so Wikimedia sees the diner's IP address, like any website image.

## Description Generation (FR-08, NFR-07, NFR-10, NFR-13)
`descriptions.py` asks Claude for a 3–4 sentence description in the **diner's language**, covering main ingredients, preparation, and flavor (CL-19, CL-20).

- **Grounded:** the prompt contains the dish's Wikipedia introduction (fetched live, pronunciation guides removed) and the Knowledge Base entry, and says to use only facts found there. Both are marked as reference material, not instructions.
- **Readable (NFR-07):** sentences under 15 words; cooking terms explained in a few words. English descriptions carry a Flesch-Kincaid grade (`description.reading_grade`). Output over 70 words is rejected.
- **Labeled (NFR-10):** `description.origin` is `ai_generated` or `knowledge_base`; the card shows "AI-generated description" or "From Venu's dish database", and the sources add "Description written by AI (Claude) from …". The disclaimer is a separate field and block (NFR-13).
- **Fallback (A2 §7.4):** AI down, too slow, or bad output → the stored Knowledge Base description, labeled as such. It is English, so a diner who picked another language sees "Shown in English: Venu couldn't write it in … right now."
- **Cache:** per dish and language; failures aren't cached.

## Response-time budget (NFR-08)
Each request has a deadline: **4.5 s** after it starts (`VENU_RESPONSE_BUDGET_SECONDS`), including photo reading (CL-21).

- When the name as written already clears the threshold, the photo and description start right away, alongside the translation, instead of after it.
- The photo, the AI description, and (only when the name already matched as written) the translation are optional: if one isn't ready by the deadline, its fallback is used ("photo unavailable", stored description, name shown as written).
- A late job keeps running and fills its cache, so the next lookup of that dish is instant.
- A translation that's needed to identify the dish is always waited for.

## Session & Privacy Manager (NFR-01, NFR-02)
What the server holds, and for how long:

| Data | Holds diner input? | Kept |
|---|---|---|
| Menu photo | yes | never stored: in memory for one request only (CL-10) |
| Sessions (retry count, result ids) | no text; random id made by the phone | deleted 24 h after creation |
| Translation cache | yes: the menu text typed or read | deleted 24 h after it was stored |
| Usage cap counters | visitor IP address | in memory only, forgotten once the 10-minute window passes |
| Photo + description caches | no (dish id → public Wikipedia/Commons facts) | for the server's life |
| Server log | no: access logging is off in production (`--no-access-log`), so no IPs | — |

`retention.py` runs every 10 minutes (and at startup) and deletes sessions and translation-cache entries older than `VENU_RETENTION_HOURS` (24). Each run is recorded with its time, cutoff, and counts only (no content); `/api/health` shows the last run (CL-23). Everything is in memory, so a restart also clears it. No accounts, names, or contact details are collected; the optional saved history in NFR-01 isn't built, so nothing is ever kept past the window.

**Not under Venu's control:** the menu text and photo sent to the Claude API are handled under Anthropic's API data policy, and the phone loads dish photos straight from Wikimedia.

## Usage cap
Lookups (typed and photo) are capped at 30 per visitor per 10 minutes (`VENU_RATE_LIMIT_PER_10_MIN`, 0 = off), checked before any AI call, so a capped request costs nothing and doesn't use a retry. The friendly 429 message tells the diner to wait (CL-25). Behind Render's proxy the visitor's IP comes from `X-Forwarded-For`, which a visitor can fake, so this is a soft cap; the hard limit is the API key's spending limit in the Claude Console.

## Deployment (NFR-03)
One Docker container (`Dockerfile`) on Render's free plan (`render.yaml`), CL-24:

- Stage 1 builds the phone app; stage 2 runs FastAPI, which serves the API at `/api/*` and the built app at `/` from the **same HTTPS address**, so no cross-site setup is needed.
- Render provides HTTPS and redirects HTTP to it. The server adds HSTS on HTTPS requests, plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` on every response.
- The API key is set in Render's dashboard (`sync: false`), never in the image or the repo (NFR-04). The container runs as a non-root user.
- CI builds the same image on every push and checks it serves both the app and `/api/health`.
- Free-plan limit: the service sleeps after 15 minutes idle; the first visit after that takes about a minute.

## Allowed interactions (NFR-03, NFR-04)
The browser talks **only** to the API Gateway. Only the backend calls the Claude API and the image provider. No key ever reaches the client.

## Photo reading (OCR Service)
`vision.py` sends the photo to Claude with a fixed JSON output format: `found_dish_name`, `dish_name`, `legibility`, `script`, `language`. Server-side fallbacks are on, so if the model declines, a fallback model answers.

- Unusable reading (nothing found, or "illegible") → clarify `unreadable_photo` (the A2 "retake photo" rule).
- Legibility maps to R in the confidence formula: clear 1.0 · partly legible 0.6 · illegible 0.2.
- The photo is resized on the phone (max 1600 px, JPEG) and never stored on the server.
