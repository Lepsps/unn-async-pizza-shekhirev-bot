import logging
import os
from contextlib import closing
from pathlib import Path

from bot.dispatcher import Dispatcher
from bot.long_polling import start_long_polling
from bot.sqlite_storage import SQLiteStorage
from bot.telegram_bot_api import TelegramBotAPI


def main() -> None:
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        raise SystemExit("Укажите TELEGRAM_TOKEN в окружении.")

    logging.basicConfig(level=logging.INFO)
    base_url = os.environ.get("TELEGRAM_BASE_URL") or "https://api.telegram.org"
    api = TelegramBotAPI(token, base_url)
    with closing(SQLiteStorage(Path("data/orders.sqlite3"))) as storage:
        try:
            start_long_polling(Dispatcher(api, storage), api)
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
