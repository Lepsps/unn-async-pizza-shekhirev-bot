from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from bot import pizza_menu
from bot.storage import OrderDraft, OrderStorage

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import CallbackQuery


async def next_prompt(
    callback: CallbackQuery,
    bot: Bot,
    order_storage: OrderStorage,
    *,
    text: str,
    options: dict[str, str] | None,
    next_draft: OrderDraft | None,
) -> None:
    message = callback.message
    if message is None:
        return
    user_id = callback.from_user.id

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
