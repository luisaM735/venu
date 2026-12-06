# Venu: one container serves the phone app and the API from the same HTTPS address.
# Build: docker build -t venu .   Run: docker run -p 8000:8000 -e ANTHROPIC_API_KEY=... venu
# The API key is never baked into the image; it comes from the host's environment (NFR-04).

# --- 1. Build the phone app (static files) ---
FROM node:20-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- 2. API + built app ---
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
# Reading-grade syllable counts need NLTK's CMU dictionary. Download it once here, so the
# running server never downloads anything (it otherwise fetches it on the first lookup).
ENV NLTK_DATA=/usr/local/share/nltk_data
RUN python -m nltk.downloader -d /usr/local/share/nltk_data cmudict
COPY backend/app backend/app
COPY data/dishes.json data/dishes.json
COPY --from=frontend /build/dist frontend/dist

# Run as a non-root user
RUN useradd --create-home venu
USER venu

ENV VENU_FRONTEND_DIST=/app/frontend/dist PORT=8000
WORKDIR /app/backend
EXPOSE 8000
# --no-access-log: don't write visitors' IP addresses to the logs (NFR-02).
# --proxy-headers: read the visitor's address and https scheme from the host's proxy.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log --proxy-headers --forwarded-allow-ips "*"
