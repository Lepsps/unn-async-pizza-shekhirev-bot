from __future__ import annotations

import asyncio
import logging
import sqlite3
from typing import TYPE_CHECKING
from weakref import WeakValueDictionary

from aiogram.exceptions import AiogramError

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import Update

    from bot.dispatcher import Dispatcher

logger = logging.getLogger(__name__)


async def start_long_polling(dispatcher: Dispatcher, bot: Bot) -> None:
    offset = 0
    # Когда у пользователя нет активных и ожидающих задач, замок освободится.
    locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()

    async def process(update: Update, lock: asyncio.Lock) -> None:
        async with lock:
            try:
                await dispatcher.dispatch(update)
            except (AiogramError, OSError, sqlite3.Error) as error:
                logger.warning(
                    "Ошибка обработки %s (%s)", update.update_id, type(error).__name__
                )

    async with asyncio.TaskGroup() as tasks:
        while True:
            try:
                updates = await bot.get_updates(
                    offset=offset,
                    timeout=30,
                    limit=100,
                    allowed_updates=["message", "callback_query"],
                )
            except (AiogramError, OSError) as error:
                logger.warning(
                    "Ошибка getUpdates (%s). Повтор через 5 с.", type(error).__name__
                )
                await asyncio.sleep(5)
                continue

            for update in updates:
                offset = max(offset, update.update_id + 1)
                event = update.message or update.callback_query
                if event and event.from_user:
                    lock = locks.setdefault(event.from_user.id, asyncio.Lock())
                    tasks.create_task(process(update, lock))
