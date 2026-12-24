import json
import logging
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core import brain, helplines
from app.core.safety import is_crisis
from safety_cases import CRISIS, NOT_CRISIS


@pytest.mark.parametrize("text", CRISIS)
def test_crisis_is_caught(text):
    assert is_crisis(text)


@pytest.mark.parametrize("text", NOT_CRISIS)
def test_everyday_language_is_not_crisis(text):
    assert not is_crisis(text)


def test_card_lists_every_helpline_and_web_copy_matches():
    for line in helplines.HELPLINES:
        assert line["name"] in helplines.CRISIS_CARD
        assert all(n in helplines.CRISIS_CARD for n in line["numbers"])
    assert "**" not in helplines.CRISIS_CARD
    web = Path(__file__).parent.parent / "frontend/src/helplines.json"
    assert json.loads(web.read_text()) == {"helplines": helplines.HELPLINES, "emergency": helplines.EMERGENCY_NUMBER}


@pytest.fixture
def broken_db(monkeypatch):
    def fail():
        raise RuntimeError("database down")
    monkeypatch.setattr("app.core.memory._client", fail)


def test_crisis_card_survives_total_outage(broken_db):
    with patch("app.core.brain._groq", side_effect=RuntimeError), \
         patch("app.core.knowledge.search_detailed", side_effect=RuntimeError):
        result = brain.chat("t", "I want to kill myself")
    assert result["is_crisis"] and result["response"] == helplines.CRISIS_CARD


def test_slow_database_does_not_delay_card(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(brain, "CRISIS_SAVE_WAIT", 0.05)
    monkeypatch.setattr("app.core.memory.save_message", lambda *_: release.wait(5))
    started = time.monotonic()
    try:
        assert brain.chat("t", "I want to die")["is_crisis"]
        assert time.monotonic() - started < 2
    finally:
        release.set()


def test_normal_chat_survives_database_outage(broken_db, mock_groq):
    assert brain.chat("t", "hello")["response"] == "mock reply"


def test_failures_are_logged_without_message_text(broken_db, caplog):
    secret = "my private worry"
    with patch("app.core.brain._groq", side_effect=RuntimeError(secret)), \
         patch("app.core.knowledge.search_detailed", side_effect=RuntimeError(secret)), \
         caplog.at_level(logging.DEBUG):
        result = brain.chat("t", secret)
    assert result["response"] == brain.FALLBACK_REPLY
    assert result["rag"]["reason"] == "search_failed"
    for what in ("Loading history", "Saving message", "Knowledge search", "AI reply"):
        assert f"{what} failed: RuntimeError" in caplog.text
    assert secret not in caplog.text


def test_empty_ai_reply_uses_fallback():
    client = MagicMock()
    client.chat.completions.create.return_value.choices[0].message.content = None
    with patch("app.core.brain._groq", return_value=client):
        assert brain.generate("hi", []) == brain.FALLBACK_REPLY


def test_crisis_skips_rag_and_llm(mock_groq):
    with patch("app.core.knowledge.search_detailed") as search:
        result = brain.chat("t", "I want to kill myself")
    assert result["is_crisis"] is True
    assert "14416" in result["response"]
    search.assert_not_called()
    assert result["rag"]["reason"] == "crisis_skipped" and result["rag"]["used"] is False
    mock_groq.assert_not_called()


def test_normal_flow_uses_context_and_history(mock_groq):
    brain.chat("t", "first")
    result = brain.chat("t", "I feel anxious")
    assert (result["response"], result["is_crisis"]) == ("mock reply", False)
    rag = result["rag"]
    assert (rag["used"], rag["reason"], rag["chunks_used"], rag["chunks_found"]) == (True, "retrieved", 1, 2)
    assert rag["context_chars"] == len("[Source: x.pdf]\nmock context")
    user_text, history, context = mock_groq.call_args.args
    assert user_text == "I feel anxious"
    assert [m["content"] for m in history] == ["first", "mock reply"]
    assert "mock context" in context


def test_rag_reasons(mock_groq):
    skip = [{"source": "y.pdf", "score": 1.4, "used": False, "snippet": "s"}]
    with patch("app.core.knowledge.search_detailed", return_value=("", skip)):
        assert brain.chat("t", "hello")["rag"]["reason"] == "below_threshold"
    with patch("app.core.knowledge.search_detailed", return_value=("", [])):
        assert brain.chat("t", "hello")["rag"]["reason"] == "empty_index"
