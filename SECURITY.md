# Security Policy

Venu is a student prototype and is not intended for production use.

## Design commitments
- API keys are stored only on the server (`backend/.env`), never in the frontend (NFR-04).
- All traffic between the phone and the backend uses HTTPS when deployed (NFR-03).
- Uploaded photos and extracted text are deleted after the retention window (NFR-01).
- No account or personal information is collected (NFR-02).

## Reporting a vulnerability
If you find a security or privacy problem, please contact the maintainer privately through GitHub (profile contact) rather than opening a public issue. Include steps to reproduce.
