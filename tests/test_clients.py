import asyncio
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
    update.message.reply_text.assert_awaited_once_with("mock reply")
    assert [m["content"] for m in memory.fetch_history("tg_42")] == ["hello", "mock reply"]
