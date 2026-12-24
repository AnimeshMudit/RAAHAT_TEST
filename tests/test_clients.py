import asyncio
import threading
from unittest.mock import AsyncMock, MagicMock, patch

from app.bot import telegram_bot
from app.cli import main as cli
from app.core import memory


def test_cli_loop(mock_groq, capsys):
    with patch("builtins.input", side_effect=["hello", "exit"]):
        cli.main()
    out = capsys.readouterr().out
    assert "RAAHAT: mock reply" in out
    assert "[RAG] used=yes (retrieved) | chunks=1/2 | injected=28 chars" in out
    assert "1. [USED] 0.512 x.pdf - mock context" in out
    assert "2. [SKIP] 1.400 y.pdf - far away text" in out
    assert [m["content"] for m in memory.fetch_history("cli")] == ["hello", "mock reply"]


def test_telegram_handler(mock_groq):
    update = MagicMock()
    update.effective_chat.id = 42
    update.message.text = "hello"
    update.message.reply_text = AsyncMock()
    asyncio.run(telegram_bot.handle_message(update, None))
    update.message.reply_text.assert_awaited_once_with("mock reply", parse_mode="HTML")
    assert [m["content"] for m in memory.fetch_history("tg_42")] == ["hello", "mock reply"]


def _update(chat_id, text):
    update = MagicMock()
    update.effective_chat.id = chat_id
    update.message.text = text
    update.message.reply_text = AsyncMock()
    return update


def test_telegram_formatting_is_escaped():
    assert telegram_bot.to_html("**Hi** 2 < 3 & <b>") == "<b>Hi</b> 2 &lt; 3 &amp; &lt;b&gt;"


def test_telegram_start():
    update = _update(1, "/start")
    asyncio.run(telegram_bot.handle_start(update, None))
    text = update.message.reply_text.await_args.args[0]
    assert "not a doctor" in text and "14416" in text


def test_telegram_slow_chat_does_not_block_others():
    release = threading.Event()

    def fake_chat(session_id, text):
        if session_id == "tg_1":
            assert release.wait(5)
        return {"response": text}

    async def scenario():
        slow, fast = _update(1, "slow"), _update(2, "fast")
        task = asyncio.create_task(telegram_bot.handle_message(slow, None))
        await asyncio.sleep(0.05)
        try:
            await asyncio.wait_for(telegram_bot.handle_message(fast, None), 2)
            fast.message.reply_text.assert_awaited_once()
            slow.message.reply_text.assert_not_awaited()
        finally:
            release.set()
        await task

    with patch("app.core.brain.chat", side_effect=fake_chat):
        asyncio.run(scenario())
    assert telegram_bot.build_app("1:x").concurrent_updates > 1
