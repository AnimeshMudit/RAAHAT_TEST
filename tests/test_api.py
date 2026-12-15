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
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
