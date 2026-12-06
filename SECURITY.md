# Security Policy

Venu is a student prototype and is not intended for production use.

## Design commitments
- API keys are stored only on the server (`backend/.env`), never in the frontend (NFR-04).
- All traffic between the phone and the backend uses HTTPS when deployed (NFR-03).
- Uploaded photos are never stored; extracted menu text and sessions are deleted after the 24-hour retention window by a job that runs every 10 minutes (NFR-01).
- No account or personal information is collected (NFR-02). The production server keeps no access log, so visitors' IP addresses aren't written anywhere.
- A per-visitor usage cap (30 lookups per 10 minutes) limits abuse of the deployed link.

## Reporting a vulnerability
If you find a security or privacy problem, please contact the maintainer privately through GitHub (profile contact) rather than opening a public issue. Include steps to reproduce.
