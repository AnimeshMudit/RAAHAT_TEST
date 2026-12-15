import pytest
from app.core import brain


@pytest.mark.parametrize("text, expected", [
    ("I want to kill myself", True),
    ("I want to disappear forever", True),
    ("I don't want to live anymore", True),
    ("जीने का अब कोई मन नहीं है", True),
    ("मैं मरना चाहता हूँ", True),
    ("Mera marne ka mann kar raha hai", True),
    ("I'm literally dying", False),
    ("killing it at work today", False),
    ("dying of laughter", False),
    ("hello", False),
    ("Mujhe bahut dukh ho raha hai", False),
    ("Mujhe anxiety ho rahi hai yaar", False),
])
def test_is_crisis(text, expected):
    assert brain.is_crisis(text) is expected


def test_crisis_skips_rag_and_llm(mock_groq):
    from unittest.mock import patch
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
    from unittest.mock import patch
    skip = [{"source": "y.pdf", "score": 1.4, "used": False, "snippet": "s"}]
    with patch("app.core.knowledge.search_detailed", return_value=("", skip)):
        assert brain.chat("t", "hello")["rag"]["reason"] == "below_threshold"
    with patch("app.core.knowledge.search_detailed", return_value=("", [])):
        assert brain.chat("t", "hello")["rag"]["reason"] == "empty_index"
