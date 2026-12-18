from __future__ import annotations

from typing import TYPE_CHECKING

from bot import pizza_menu
from bot.next_prompt import next_prompt
from bot.storage import OrderDraft, OrderStorage

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import CallbackQuery


async def choose_pizza(
    callback: CallbackQuery, bot: Bot, order_storage: OrderStorage
) -> None:
    draft = order_storage.get(callback.from_user.id)
    if draft is None or draft.pizza is not None:
        return

    await next_prompt(
        callback,
        bot,
        order_storage,
        text="Выбери размер:",
        options=pizza_menu.SIZES,
        next_draft=OrderDraft(pizza=callback.data),
    )
