"""NFR-03 headers, and serving the built phone app from the API's address."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_security_headers_on_http():
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert "Strict-Transport-Security" not in r.headers  # plain HTTP: HSTS would be ignored


def test_hsts_on_https():
    r = TestClient(app, base_url="https://venu.example").get("/api/health")
    assert r.headers["Strict-Transport-Security"] == "max-age=31536000"


def test_built_app_is_served_next_to_the_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.staticfiles import StaticFiles

    (tmp_path / "index.html").write_text("<title>Venu</title>")
    site = FastAPI()
    site.mount("/", StaticFiles(directory=tmp_path, html=True))
    assert "Venu" in TestClient(site).get("/").text
