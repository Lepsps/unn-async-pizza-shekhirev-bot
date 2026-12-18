from __future__ import annotations

from typing import TYPE_CHECKING

from bot import pizza_menu
from bot.next_prompt import next_prompt
from bot.storage import OrderStorage

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import CallbackQuery


async def choose_drink(
    callback: CallbackQuery, bot: Bot, order_storage: OrderStorage
) -> None:
    draft = order_storage.get(callback.from_user.id)
    if draft is None or draft.pizza is None or draft.size is None:
        return

    await next_prompt(
        callback,
        bot,
        order_storage,
        text=pizza_menu.format_order_summary(draft.pizza, draft.size, callback.data),
        options=None,
        next_draft=None,
    )
