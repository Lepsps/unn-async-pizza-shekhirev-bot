from __future__ import annotations

from typing import TYPE_CHECKING

from bot import pizza_menu
from bot.storage import OrderDraft, OrderStorage

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import Message


async def handle_message(
    message: Message, bot: Bot, order_storage: OrderStorage
) -> None:
    if message.text != "/start" or message.from_user is None:
        return

    await bot.send_message(
        chat_id=message.chat.id,
        text="Выбери пиццу:",
        reply_markup=pizza_menu.keyboard(pizza_menu.PIZZAS),
    )
    order_storage.save(message.from_user.id, OrderDraft())
