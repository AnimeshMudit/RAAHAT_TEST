from app.core import memory


def test_temporary_history_is_separate_and_limited():
    for i in range(25):
        memory.temporary("a").save("user", f"m{i}")
    memory.temporary("b").save("assistant", "other")
    assert [m["content"] for m in memory.temporary("a").fetch(3)] == ["m22", "m23", "m24"]
    assert len(memory.temporary("a").fetch(100)) == 20
    memory.temporary("a").clear()
    assert memory.temporary("a").fetch() == []
    assert len(memory.temporary("b").fetch()) == 1
