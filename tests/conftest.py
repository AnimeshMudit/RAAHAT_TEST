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


class FakeSupabase:
    """Tiny in-memory stand-in for the supabase-py table API used by memory.py."""

    def __init__(self):
        self.tables = {"users": [], "messages": []}

    def table(self, name):
        return FakeQuery(self.tables, name)


class FakeQuery:
    def __init__(self, tables, name):
        self.tables, self.name = tables, name
        self.op, self.payload, self.filters, self.desc, self.n = "select", None, [], False, None

    def select(self, *_):
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def order(self, _col, desc=False):
        self.desc = desc
        return self

    def limit(self, n):
        self.n = n
        return self

    def execute(self):
        rows = self.tables[self.name]
        if self.op == "insert":
            row = {"id": f"{self.name}-{len(rows) + 1}", **self.payload}
            rows.append(row)
            return MagicMock(data=[row])
        hit = [r for r in rows if all(r.get(c) == v for c, v in self.filters)]
        if self.op == "delete":
            self.tables[self.name][:] = [r for r in rows if r not in hit]
            return MagicMock(data=hit)
        hit = hit[::-1] if self.desc else hit
        return MagicMock(data=hit[: self.n] if self.n else hit)


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    from app.core import memory
    db = FakeSupabase()
    memory._user_id.cache_clear()
    monkeypatch.setattr(memory, "_client", lambda: db)
    yield db
    memory._user_id.cache_clear()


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
