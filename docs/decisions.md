# Decisions and Change Log

Records each change from the Assignment 2 design: what changed, why, and its effect.

| ID | Date | What changed | Why | Effect |
|---|---|---|---|---|
| CL-01 | 2026-12-02 | Client: native mobile app → **mobile web app** (React + FastAPI) | Deployable by link for reviewers; no install needed | Client/Gateway boundary unchanged (NFR-03, NFR-04) |
| CL-02 | 2026-12-02 | FR-01/FR-02 split: printed = **Must**, handwritten + non-Latin = **Should** | A2 listed them as Must but scheduled them as a stretch goal (instructor feedback) | Core loop validated on printed menus first; handwritten measured separately |
| CL-03 | 2026-12-02 | Confidence score defined: `0.3R + 0.5M + 0.2G` with an M < 0.60 floor | A2 used a 70% threshold without defining the score (instructor feedback) | FR-05 boundary tests can check exact values |
| CL-04 | 2026-12-02 | Claude API chosen for vision + descriptions | One provider for both AI steps; handles handwriting and non-Latin scripts | Key stays server-side (NFR-04) |
| CL-05 | 2026-12-02 | "Confirmed match" → "Likely match — please review"; "Confirmed by you" only after Accept | "Confirmed" overstated an unreviewed result (instructor feedback) | NFR-06 updated; diner keeps final say |
