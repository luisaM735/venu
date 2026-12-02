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

> Add a row whenever AI produces code, tests, or text you keep, change, or throw away. The *rejected* and *revised* rows are the most valuable evidence.
