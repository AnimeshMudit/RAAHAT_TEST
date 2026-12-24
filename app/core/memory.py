"""Chat history. Every store has the same three methods, so brain.py doesn't care which it gets."""
from collections import defaultdict, deque

from postgrest import SyncPostgrestClient


class PatientHistory:
    """A patient's saved history, using a connection limited to the signed-in person."""

    def __init__(self, db: SyncPostgrestClient, patient_id: str):
        self.db, self.patient_id = db, patient_id

    def fetch(self, limit: int = 10, before: int | None = None) -> list[dict]:
        """Last `limit` messages, oldest first. `before` is a message id, for loading older ones."""
        query = (self.db.from_("chat_messages").select("id,role,content,is_crisis,created_at")
                 .eq("patient_id", self.patient_id))
        if before is not None:
            query = query.lt("id", before)
        return list(reversed(query.order("id", desc=True).limit(limit).execute().data))

    def save(self, role: str, content: str, is_crisis: bool = False) -> None:
        self.db.from_("chat_messages").insert(
            {"patient_id": self.patient_id, "role": role, "content": content, "is_crisis": is_crisis},
            returning="minimal",
        ).execute()

    def clear(self) -> None:
        self.db.from_("chat_messages").delete(returning="minimal").eq("patient_id", self.patient_id).execute()


class TemporaryHistory:
    """Kept in memory only and lost on restart. For the CLI, and Telegram until accounts can be linked."""

    def __init__(self, keep: int = 20):
        self._messages: deque[dict] = deque(maxlen=keep)

    def fetch(self, limit: int = 10) -> list[dict]:
        return list(self._messages)[-limit:]

    def save(self, role: str, content: str, is_crisis: bool = False) -> None:
        self._messages.append({"role": role, "content": content, "is_crisis": is_crisis})

    def clear(self) -> None:
        self._messages.clear()


_temporary: defaultdict[str, TemporaryHistory] = defaultdict(TemporaryHistory)


def temporary(session_id: str) -> TemporaryHistory:
    return _temporary[session_id]
