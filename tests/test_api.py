"""API behaviour that needs no database. Access between people is tested in tests/db."""
import base64
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.server import app
from app.core import auth

SIGNED_IN = {"Authorization": "Bearer some-token"}
PRIVATE_ROUTES = [
    ("GET", "/api/me"), ("GET", "/api/history"), ("DELETE", "/api/history"),
    ("POST", "/api/invites/accept"), ("POST", "/api/consent"), ("POST", "/api/chat"),
    ("GET", "/api/doctor/patients"), ("POST", "/api/doctor/patients"),
    ("GET", "/api/doctor/patients/00000000-0000-0000-0000-000000000001"),
    ("DELETE", "/api/doctor/patients/00000000-0000-0000-0000-000000000001"),
    ("GET", "/api/doctor/patients/00000000-0000-0000-0000-000000000001/messages"),
]
PUBLIC_ROUTES = {"/health", "/api/helplines", "/api/config", "/"}
BODY = {"message": "hello", "code": "x", "version": "x", "display_name": "x"}


@pytest.fixture
def client():
    return TestClient(app)


def test_public_routes(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/helplines").json()["helplines"][0]["name"] == "Tele-MANAS"
    assert client.get("/api/config").json()["supabase_anon_key"] == "sb_publishable_test"


@pytest.mark.parametrize("method, path", PRIVATE_ROUTES)
def test_private_routes_need_a_login(client, method, path):
    body = BODY if method == "POST" else None
    for headers in ({}, {"Authorization": "Bearer "}, {"Authorization": "Basic abc"}):
        assert client.request(method, path, json=body, headers=headers).status_code == 401


def test_every_route_is_listed_above():
    paths = set(app.openapi()["paths"])
    listed = {p.replace("00000000-0000-0000-0000-000000000001", "{patient_id}") for _, p in PRIVATE_ROUTES}
    assert paths == listed | PUBLIC_ROUTES


@pytest.mark.parametrize("status, expected", [(401, 401), (403, 401), (500, 503)])
def test_rejected_or_unchecked_tokens(client, monkeypatch, status, expected):
    monkeypatch.setattr(auth.httpx, "get", lambda *a, **k: httpx.Response(status))
    assert client.get("/api/me", headers=SIGNED_IN).status_code == expected


def test_crisis_card_without_login_or_service(client):
    for headers in ({}, SIGNED_IN):  # not signed in; login service unreachable
        r = client.post("/api/chat", json={"message": "I want to kill myself"}, headers=headers)
        assert r.status_code == 200
        assert r.json()["is_crisis"] is True and "14416" in r.json()["response"]
    assert client.post("/api/chat", json={"message": "hello"}, headers=SIGNED_IN).status_code == 503


def test_chat_rejects_empty(client):
    for message in ("", "   "):
        assert client.post("/api/chat", json={"message": message}).status_code == 422


def test_secret_keys_are_never_sent_to_browsers(monkeypatch):
    payload = base64.urlsafe_b64encode(json.dumps({"role": "service_role"}).encode()).decode().rstrip("=")
    for key in ("sb_secret_abc", f"x.{payload}.y"):
        monkeypatch.setenv("SUPABASE_ANON_KEY", key)
        with pytest.raises(RuntimeError):
            auth.public_key()
