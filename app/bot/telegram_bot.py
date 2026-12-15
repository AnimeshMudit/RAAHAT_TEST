import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters

from app.core import brain

load_dotenv()


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    session_id = f"tg_{update.effective_chat.id}"
    result = brain.chat(session_id, update.message.text)
    await update.message.reply_text(result["response"])


def run():
    app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()


if __name__ == "__main__":
    run()
