import asyncio
import html
import os
import re
from collections import defaultdict

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from app.core import brain, memory
from app.core.helplines import EMERGENCY_NUMBER, HELPLINES

load_dotenv()

WELCOME = (
    "Hi, I'm RAAHAT (राहत). You can talk to me about how you're feeling, in English, Hindi or Hinglish.\n\n"
    "I'm an AI companion, not a doctor, and no one is monitoring this chat live. "
    f"If you're in danger or thinking of hurting yourself, please call {HELPLINES[0]['name']} on "
    f"{HELPLINES[0]['numbers'][0]} or {EMERGENCY_NUMBER}.\n\n"
    "How are you feeling today?"
)

# Chats run side by side, but each chat's own messages are answered in order.
_chat_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


def to_html(text: str) -> str:
    """Escape the text for Telegram and turn **bold** into real bold."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    async with _chat_locks[chat_id]:
        result = await asyncio.to_thread(brain.chat, memory.temporary(f"tg_{chat_id}"), update.message.text)
        await update.message.reply_text(to_html(result["response"]), parse_mode=ParseMode.HTML)


async def handle_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    brain.log_failure("Telegram update", context.error)


def build_app(token: str):
    app = ApplicationBuilder().token(token).concurrent_updates(True).build()
    app.add_handler(CommandHandler(["start", "help"], handle_start, filters.UpdateType.MESSAGE))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(handle_error)
    return app


def run():
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_TOKEN is not set. Add it to .env.")
    build_app(token).run_polling()


if __name__ == "__main__":
    run()
