"""Chat pipeline: crisis check -> FAISS lookup -> one Groq call. Shared by web, CLI and Telegram."""
import logging
import os
import threading

from dotenv import load_dotenv
from groq import Groq

from app.core import knowledge, memory
from app.core.helplines import CRISIS_CARD
from app.core.safety import is_crisis

load_dotenv()

logger = logging.getLogger(__name__)

MODEL = "openai/gpt-oss-120b"
HISTORY_LIMIT = 10
CRISIS_SAVE_WAIT = 2.0  # seconds; a slow database must not hold back the helpline card
FALLBACK_REPLY = "I'm having trouble responding right now. Please try again in a moment."

SYSTEM_PROMPT = """You are RAAHAT, a calm, emotionally intelligent companion for emotional support.
Speak warmly and concisely (under 3 sentences). Be supportive without sounding clinical or like a therapist.
Match the user's energy. Sometimes just reflect and sit with their feelings instead of offering fixes.
You are not a doctor and must not diagnose. Reply in the language the user writes in (English, Hindi or Hinglish).
If background material is provided, use it only when it genuinely helps; never quote it verbatim."""

_client: Groq | None = None


def _groq() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return _client


def generate(user_text: str, history: list[dict], context: str = "") -> str:
    """One non-streaming Groq call: system prompt (+ retrieved context) + recent history + message."""
    system = SYSTEM_PROMPT + (f"\n\nBackground material:\n{context}" if context else "")
    messages = [{"role": "system", "content": system}, *history[-HISTORY_LIMIT:],
                {"role": "user", "content": user_text}]
    try:
        resp = _groq().chat.completions.create(
            model=MODEL, messages=messages, temperature=0.65, max_tokens=500
        )
        reply = (resp.choices[0].message.content or "").strip()
    except Exception as e:
        log_failure("AI reply", e)
        return FALLBACK_REPLY
    if not reply:
        logger.error("AI reply was empty (finish_reason=%s)", resp.choices[0].finish_reason)
        return FALLBACK_REPLY
    return reply


def log_failure(what: str, error: Exception) -> None:
    """Log the error type only: exception text can contain what the person wrote."""
    logger.error("%s failed: %s", what, type(error).__name__)


def _load_history(session_id: str) -> list[dict]:
    try:
        return memory.fetch_history(session_id, HISTORY_LIMIT)
    except Exception as e:
        log_failure("Loading history", e)
        return []


def _save(session_id: str, role: str, content: str) -> None:
    try:
        memory.save_message(session_id, role, content)
    except Exception as e:
        log_failure("Saving message", e)


def _save_crisis_turn(session_id: str, user_text: str) -> None:
    """Save in the background and wait only briefly, so the card always goes out quickly."""
    def save():
        _save(session_id, "user", user_text)
        _save(session_id, "assistant", CRISIS_CARD)
    worker = threading.Thread(target=save, daemon=True)
    worker.start()
    worker.join(CRISIS_SAVE_WAIT)


def chat(session_id: str, user_text: str) -> dict:
    """Full turn: crisis check -> memory -> RAG -> Groq -> memory.

    The crisis check runs before anything that can fail, and a database outage never blocks a reply.
    Returns {"response", "is_crisis", "rag"}; "rag" is debug info for the CLI only.
    """
    crisis = is_crisis(user_text)
    chunks, context, search_failed = [], "", False
    if crisis:
        reply = CRISIS_CARD
        _save_crisis_turn(session_id, user_text)
    else:
        history = _load_history(session_id)
        _save(session_id, "user", user_text)
        try:
            context, chunks = knowledge.search_detailed(user_text)
        except Exception as e:
            search_failed = True
            log_failure("Knowledge search", e)
        reply = generate(user_text, history, context)
        _save(session_id, "assistant", reply)

    used = sum(c["used"] for c in chunks)
    reason = ("crisis_skipped" if crisis else "search_failed" if search_failed
              else "empty_index" if not chunks else "retrieved" if used else "below_threshold")
    rag = {"used": used > 0, "reason": reason, "chunks_used": used, "chunks_found": len(chunks),
           "context_chars": len(context), "closest": chunks}
    return {"response": reply, "is_crisis": crisis, "rag": rag}
