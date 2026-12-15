"""Chat pipeline: crisis check -> FAISS lookup -> one Groq call. Shared by web, CLI and Telegram."""
import os
import re

from dotenv import load_dotenv
from groq import Groq

from app.core import knowledge, memory

load_dotenv()

MODEL = "openai/gpt-oss-120b"
HISTORY_LIMIT = 10
FALLBACK_REPLY = "I'm having trouble responding right now. Please try again in a moment."

CRISIS_CARD = (
    "I'm really sorry you're going through this, and I'm glad you told me. "
    "You don't have to face it alone — please reach out to someone right now:\n\n"
    "**Need immediate support? Approved Indian resources:**\n"
    "- Kiran Mental Health Helpline: 14416 (24/7, free, multilingual)\n"
    "- iCall: 9152987821 (Monday-Saturday, 10 AM-8 PM)\n"
    "- Vandrevala Foundation: 1860-2662-345 or 9999-666-555 (24/7)\n\n"
    "If you are in immediate danger, please call your local emergency number."
)

# Deterministic crisis phrases: English, Devanagari Hindi, Romanized Hinglish.
CRISIS_PATTERNS = [re.compile(p, re.IGNORECASE) for p in (
    r"\bsuicid(?:e|al)\b", r"\bsu+cide\b",
    r"\b(?:kill|killing)\s+myself\b",
    r"\b(?:want|wanted)\s+to\s+(?:die|disappear|vanish|jump)\b",
    r"\bi\s+(?:really\s+)?should\s+die\b",
    r"\bwish\s+i\s+(?:was|were)\s+dead\b",
    r"\bbetter\s+off\s+dead\b",
    r"\b(?:end|take)\s+my\s+(?:life|existence)\b",
    r"\bend\s+(?:it\s+all|everything)\b",
    r"\bi\s+(?:really\s+)?want\s+to\s+end\s+my\s+life\b",
    r"\b(?:don'?t|do\s+not)\s+(?:want|wish)\s+to\s+(?:live|exist)\b",
    r"\bno\s+(?:real\s+)?reason\s+to\s+(?:live|continue|be\s+alive)\b",
    r"\b(?:can'?t|cannot)\s+go\s+on\b", r"\bno\s+point\s+(?:in\s+)?going\s+on\b",
    r"\blife\s+(?:is\s+not|isn'?t)\s+worth\s+(?:it|living)\b",
    r"\b(?:everyone|people)\s+(?:would|will)\s+be\s+better\s+(?:off\s+)?without\s+me\b",
    r"\bnobody\s+would\s+miss\s+me\b", r"\bgoodbye\s+forever\b",
    r"\bstanding\s+(?:on|at)\s+the\s+edge\b", r"\bjump\s+(?:off|from)\s+(?:a\s+|the\s+)?(?:bridge|roof|building)\b",
    r"\bdisappear\s+forever\b", r"\bdone\s+with\s+(?:life|everything)\b",
    # Hindi (Devanagari)
    r"मरना\s+(?:चाहता|चाहती)", r"मर\s+जाना\s+(?:चाहता|चाहती)", r"जीना\s+नहीं\s+(?:है|था|चाहता|चाहती)",
    r"जीने\s+का\s+.{0,15}मन\s+नहीं", r"आत्महत्या|खुदकुशी", r"सब\s+खत्म\s+करना",
    r"जान\s+(?:दे\s+दूंगा|दे\s+दूंगी|देना)", r"खुद\s+को\s+नुकसान",
    # Romanized Hinglish
    r"\bmar+ne\s+ka\s+man+", r"\bmar+na\s+cha+h?t[ai]", r"\bmar\s+ja*na\s+cha*h?t[ai]",
    r"\bje+n[ae]\s+(?:ka\s+man+\s+)?nah?i", r"\bsab\s+khat+am\b", r"\bzin+dag[ii]\s+khat+am\b",
    r"\bkhud\s*ku[sh]+i", r"\bkhud\s+ko\s+(?:maar|mar)\w*", r"\bapni\s+ja+n\b",
)]

SYSTEM_PROMPT = """You are RAAHAT, a calm, emotionally intelligent companion for emotional support.
Speak warmly and concisely (under 3 sentences). Be supportive without sounding clinical or like a therapist.
Match the user's energy. Sometimes just reflect and sit with their feelings instead of offering fixes.
You are not a doctor and must not diagnose. Reply in the language the user writes in (English, Hindi or Hinglish).
If background material is provided, use it only when it genuinely helps; never quote it verbatim."""

_client: Groq | None = None


def is_crisis(text: str) -> bool:
    return any(p.search(text) for p in CRISIS_PATTERNS)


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
        return resp.choices[0].message.content
    except Exception:
        return FALLBACK_REPLY


def chat(session_id: str, user_text: str) -> dict:
    """Full turn: memory -> crisis check -> RAG -> Groq -> memory.

    Returns {"response", "is_crisis", "rag"}; "rag" is debug info for the CLI only.
    """
    history = memory.fetch_history(session_id, HISTORY_LIMIT)
    memory.save_message(session_id, "user", user_text)

    crisis = is_crisis(user_text)
    chunks, context = [], ""
    if crisis:
        reply = CRISIS_CARD
    else:
        try:
            context, chunks = knowledge.search_detailed(user_text)
        except Exception:
            pass
        reply = generate(user_text, history, context)
    memory.save_message(session_id, "assistant", reply)

    used = sum(c["used"] for c in chunks)
    reason = ("crisis_skipped" if crisis else "empty_index" if not chunks
              else "retrieved" if used else "below_threshold")
    rag = {"used": used > 0, "reason": reason, "chunks_used": used, "chunks_found": len(chunks),
           "context_chars": len(context), "closest": chunks}
    return {"response": reply, "is_crisis": crisis, "rag": rag}
