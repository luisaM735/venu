# Decisions and Change Log

Records each change from the Assignment 2 design: what changed, why, and its effect.

| ID | Date | What changed | Why | Effect |
|---|---|---|---|---|
| CL-01 | 2026-12-02 | Client: native mobile app → **mobile web app** (React + FastAPI) | Deployable by link for reviewers; no install needed | Client/Gateway boundary unchanged (NFR-03, NFR-04) |
| CL-02 | 2026-12-02 | FR-01/FR-02 split: printed = **Must**, handwritten + non-Latin = **Should** | A2 listed them as Must but scheduled them as a stretch goal (instructor feedback) | Core loop validated on printed menus first; handwritten measured separately |
| CL-03 | 2026-12-02 | Confidence score defined: `0.3R + 0.5M + 0.2G` with an M < 0.60 floor | A2 used a 70% threshold without defining the score (instructor feedback) | FR-05 boundary tests can check exact values |
| CL-04 | 2026-12-02 | Claude API chosen for vision + descriptions | One provider for both AI steps; handles handwriting and non-Latin scripts | Key stays server-side (NFR-04) |
| CL-06 | 2026-12-02 | Below-threshold matches are shown *on the clarification screen* as "Best guess — please confirm," never as a finished result | A2 §7.3 says low-confidence matches go straight to clarification, while NFR-06 defines a "Best guess" label. Implementation had to reconcile the two | Diner sees the candidate to help them rephrase, but can't accept it as a result |
| CL-07 | 2026-12-02 | Retry counting made exact: the first failure isn't a retry; reject and low confidence both count; failure 3 → fallback | A2 said "max 2 retries" without saying what counts as one | `routing.after_failure()` is the single place this is decided; tested at each step |
| CL-08 | 2026-12-04 | Model: `claude-sonnet-5-5` → **`claude-opus-5-5`** for photo reading | Current recommended default model; photo reading cost stays at a fraction of a cent per photo | Set in `VENU_MODEL`; can be changed without code changes |
| CL-09 | 2026-12-04 | An unreadable photo counts as a try; a bad file or a reading-service outage does not | A diner who keeps sending unreadable photos should reach "ask your server", but an outage or wrong file type isn't their fault | `unreadable_photo` clarify reason; 400/415/503 responses leave the retry count unchanged |
| CL-10 | 2026-12-04 | Photos are never stored, not even for the 24-hour window | Nothing in the flow needs the photo after it is read; the strictest option is simplest | NFR-01 met by design for photos; only the read text is returned |
| CL-11 | 2026-12-04 | Venu shows what it read from the photo ("Venu clearly read: …") | A misreading is the most likely error; showing it lets the diner catch it (human review of the AI step) | Added `read_from_photo` to the contract |
| CL-12 | 2026-12-04 | Two matching rules added to the M term: input containing a dish's full name plus extra words scores ≥ 0.90; input that is only part of a longer name is capped at 0.60 | Real menu text adds words ("Toko Tonkotsu Ramen"), and a single word like "chicken" otherwise matched "chicken mole" at 74% and showed it as a likely match | Menu-style names match; vague words go to clarification with a best guess |
| CL-13 | 2026-12-04 | Knowledge base: 4 → 51 dishes, with aliases in the dish's own script (ผัดไทย, 麻婆豆腐, 김치찌개 …) | Slice 3 scope (30–50+); native-script aliases let photo readings of non-Latin menus match without translation | Descriptions are AI-drafted and still need my review |
| CL-05 | 2026-12-02 | "Confirmed match" → "Likely match — please review"; "Confirmed by you" only after Accept | "Confirmed" overstated an unreviewed result (instructor feedback) | NFR-06 updated; diner keeps final say |
