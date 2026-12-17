from __future__ import annotations

import asyncio
import logging
import sqlite3
from typing import TYPE_CHECKING

from aiogram.exceptions import AiogramError

if TYPE_CHECKING:
    from aiogram import Bot, Dispatcher
    from aiogram.types import Update

logger = logging.getLogger(__name__)


async def start_long_polling(dispatcher: Dispatcher, bot: Bot) -> None:
    offset = 0
    allowed_updates = dispatcher.resolve_used_update_types()

    async def process(update: Update) -> None:
        try:
            await dispatcher.feed_update(bot, update)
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
                    allowed_updates=allowed_updates,
                )
            except (AiogramError, OSError) as error:
                logger.warning(
                    "Ошибка getUpdates (%s). Повтор через 5 с.", type(error).__name__
                )
                await asyncio.sleep(5)
                continue

            for update in updates:
                offset = max(offset, update.update_id + 1)
                tasks.create_task(process(update))
