# Contributing to Venu

Thanks for your interest! Venu is a student project (CEN 4010, Fall 2026), but issues and suggestions are welcome.

## Getting started
Follow **Setup** in the [README](README.md), then run `pytest` in `backend/` to confirm everything passes.

## Branches and commits
- Work on a branch: `feature/<short-name>` or `fix/<short-name>`.
- Write commit messages in the imperative and reference the requirement when relevant:
  `Add confidence gate routing (FR-05)`
- Keep each commit focused on one change.

## Pull requests
- Describe what changed and which requirements (FR/NFR) it affects.
- Add or update tests for any behavior change.
- `pytest` must pass (CI runs it automatically).

## Changes that need extra review
Report §8.4 lists these. Explain them clearly in the PR:
- The confidence threshold, formula weights, or routing logic (FR-05)
- API key or credential handling (NFR-04)
- Data retention or deletion (NFR-01)
- Consent for saving history (NFR-02)
- How AI-generated text or the "generic recipe" disclaimer is shown (NFR-10, NFR-13)

## Never commit
- API keys or `.env` files
- Personal data, faces, or unlicensed images

## Reporting a security issue
Please don't open a public issue. See [SECURITY.md](SECURITY.md).
