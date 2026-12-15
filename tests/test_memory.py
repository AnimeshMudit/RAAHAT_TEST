from app.core import memory


def test_save_fetch_clear(fake_db):
    for i in range(12):
        memory.save_message("a", "user" if i % 2 == 0 else "assistant", f"m{i}")
    memory.save_message("b", "assistant", "other")

    last = memory.fetch_history("a", limit=10)
    assert [m["content"] for m in last] == [f"m{i}" for i in range(2, 12)]
    assert last[1]["role"] == "assistant"
    assert memory.fetch_history("b") == [{"role": "assistant", "content": "other"}]

    memory.clear_history("a")
    assert memory.fetch_history("a") == []
    assert len(memory.fetch_history("b")) == 1


def test_users_row_created_once_per_session(fake_db):
    memory.save_message("web", "user", "x")
    memory.save_message("web", "user", "y")
    memory.save_message("cli", "user", "z")
    assert sorted(u["username"] for u in fake_db.tables["users"]) == ["cli", "web"]
    assert {m["user_id"] for m in fake_db.tables["messages"]} == {u["id"] for u in fake_db.tables["users"]}


def test_assistant_role_stored_as_ai(fake_db):
    memory.save_message("web", "assistant", "hi")
    assert fake_db.tables["messages"][0]["role"] == "ai"
