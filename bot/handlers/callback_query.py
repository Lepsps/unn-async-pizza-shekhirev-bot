from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from bot import pizza_menu
from bot.storage import OrderDraft, OrderStorage

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import CallbackQuery


async def handle_callback_query(
    callback: CallbackQuery, bot: Bot, order_storage: OrderStorage
) -> None:
    message = callback.message
    option = callback.data
    if message is None or option is None:
        return

    user_id = callback.from_user.id
    draft = order_storage.get(user_id)
    if draft is None:
        return

    if draft.pizza is None:
        if option not in pizza_menu.PIZZAS:
            return
        text, options = "Выбери размер:", pizza_menu.SIZES
        next_draft = OrderDraft(pizza=option)
    elif draft.size is None:
        if option not in pizza_menu.SIZES:
            return
        text, options = "Выбери напиток:", pizza_menu.DRINKS
        next_draft = OrderDraft(pizza=draft.pizza, size=option)
    else:
        if option not in pizza_menu.DRINKS:
            return
        text = pizza_menu.format_order_summary(draft.pizza, draft.size, option)
        options = None
        next_draft = None

    # Даже при ошибке одного метода ждём остальные до следующего шага.
    sent, deleted, answered = await asyncio.gather(
        bot.send_message(
            chat_id=message.chat.id,
            text=text,
            reply_markup=pizza_menu.keyboard(options) if options else None,
        ),
        bot.delete_message(chat_id=message.chat.id, message_id=message.message_id),
        bot.answer_callback_query(callback_query_id=callback.id),
        return_exceptions=True,
    )
    if isinstance(sent, BaseException):
        raise sent
    if next_draft is None:
        order_storage.remove(user_id)
    else:
        order_storage.save(user_id, next_draft)
    for result in (deleted, answered):
        if isinstance(result, BaseException):
            raise result
