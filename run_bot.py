import logging
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.bot.telegram_bot import run

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines include the bot token
    logging.info("Starting RAAHAT Bot...")
    run()
