import pytest
from fastapi.testclient import TestClient

from app.api.server import app


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_history_and_clear(client, mock_groq):
    r = client.post("/api/chat", json={"message": "hi there"})
    assert r.status_code == 200
    assert r.json() == {"response": "mock reply", "is_crisis": False}

    msgs = client.get("/api/history").json()["messages"]
    assert [(m["role"], m["content"]) for m in msgs] == [("user", "hi there"), ("assistant", "mock reply")]

    assert client.delete("/api/history").status_code == 200
    assert client.get("/api/history").json()["messages"] == []


def test_chat_crisis(client, mock_groq):
    r = client.post("/api/chat", json={"message": "I want to kill myself"}).json()
    assert r["is_crisis"] is True and "14416" in r["response"]


def test_chat_rejects_empty(client):
    for message in ("", "   "):
        assert client.post("/api/chat", json={"message": message}).status_code == 422


def test_helplines(client):
    body = client.get("/api/helplines").json()
    assert body["helplines"][0]["name"] == "Tele-MANAS" and body["emergency"] == "112"


def test_history_errors_are_clean(client, monkeypatch):
    def fail():
        raise RuntimeError("private detail")
    monkeypatch.setattr("app.core.memory._client", fail)
    for response in (client.get("/api/history"), client.delete("/api/history")):
        assert response.status_code == 503 and "private detail" not in response.text
