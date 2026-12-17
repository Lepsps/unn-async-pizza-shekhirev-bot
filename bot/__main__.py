import asyncio
import logging
import os
from contextlib import closing
from pathlib import Path

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from bot.dispatcher import create_dispatcher
from bot.long_polling import start_long_polling
from bot.sqlite_storage import SQLiteStorage


def create_bot() -> Bot:
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        raise SystemExit("Укажите TELEGRAM_TOKEN в окружении.")

    base_url = os.environ.get("TELEGRAM_BASE_URL") or "https://api.telegram.org"
    session = AiohttpSession(
        api=TelegramAPIServer.from_base(base_url.rstrip("/")),
        timeout=40,
    )
    return Bot(token=token, session=session)


async def main() -> None:
    async with create_bot() as bot:
        with closing(SQLiteStorage(Path("data/orders.sqlite3"))) as storage:
            await start_long_polling(create_dispatcher(storage), bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
