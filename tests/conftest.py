import os
import socket
from unittest.mock import MagicMock, patch

import pytest

os.environ["GROQ_API_KEY"] = "mock-groq-key"

# Block real network access during tests (loopback only).
_connect = socket.socket.connect


def _guarded_connect(self, address):
    if address[0] not in ("127.0.0.1", "localhost", "::1"):
        raise RuntimeError(f"Real network connection to {address[0]} is blocked during tests.")
    return _connect(self, address)


socket.socket.connect = _guarded_connect


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    """Never use real settings from .env, and start each test with empty temporary history."""
    from app.core import memory
    monkeypatch.setenv("SUPABASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "sb_publishable_test")
    memory._temporary.clear()


MOCK_CONTEXT = "[Source: x.pdf]\nmock context"
MOCK_CHUNKS = [
    {"source": "x.pdf", "score": 0.512, "used": True, "snippet": "mock context"},
    {"source": "y.pdf", "score": 1.4, "used": False, "snippet": "far away text"},
]


@pytest.fixture
def mock_groq():
    """Replace the Groq call and the FAISS lookup; yields the generate() mock."""
    with patch("app.core.brain.generate", return_value="mock reply") as gen, \
         patch("app.core.knowledge.search_detailed", return_value=(MOCK_CONTEXT, MOCK_CHUNKS)):
        yield gen
