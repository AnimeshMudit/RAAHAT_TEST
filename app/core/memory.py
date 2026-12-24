"""Chat history in Supabase, keyed by session_id ("web", "cli", "tg_<chat_id>").

Uses the existing tables: users(id, username, password_hash, auth_provider, is_verified)
and messages(user_id -> users.id, role, content, created_at). Each session_id gets one
lightweight users row (username = session_id) so the messages foreign key is satisfied.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv
from supabase import Client, ClientOptions, create_client

load_dotenv()

# Stored roles in the live DB are "user" / "ai"; the rest of the app uses "assistant".
_TO_DB = {"assistant": "ai"}
_FROM_DB = {"ai": "assistant"}


@lru_cache(maxsize=1)
def _client() -> Client:
    options = ClientOptions(postgrest_client_timeout=10)
    return create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"), options=options)


@lru_cache(maxsize=256)
def _user_id(session_id: str) -> str:
    """Get (or lazily create) the users row for this session and return its id."""
    users = _client().table("users")
    found = users.select("id").eq("username", session_id).limit(1).execute()
    if found.data:
        return found.data[0]["id"]
    row = {"username": session_id, "password_hash": None, "auth_provider": "local", "is_verified": True}
    return users.insert(row).execute().data[0]["id"]


def save_message(session_id: str, role: str, content: str) -> None:
    _client().table("messages").insert(
        {"user_id": _user_id(session_id), "role": _TO_DB.get(role, role), "content": content}
    ).execute()


def fetch_history(session_id: str, limit: int = 10) -> list[dict]:
    """Last `limit` messages, oldest first, as [{"role": "user"|"assistant", "content": str}]."""
    rows = (
        _client().table("messages").select("role,content")
        .eq("user_id", _user_id(session_id))
        .order("created_at", desc=True).limit(limit).execute().data
    )
    return [{"role": _FROM_DB.get(r["role"], r["role"]), "content": r["content"]} for r in reversed(rows)]


def clear_history(session_id: str) -> None:
    _client().table("messages").delete().eq("user_id", _user_id(session_id)).execute()
