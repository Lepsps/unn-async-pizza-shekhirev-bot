from aiogram import Dispatcher
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.fsm.strategy import FSMStrategy

from bot.handlers.callback_query import handle_callback_query
from bot.handlers.message import handle_message
from bot.storage import OrderStorage


def create_dispatcher(order_storage: OrderStorage) -> Dispatcher:
    dispatcher = Dispatcher(
        order_storage=order_storage,
        fsm_strategy=FSMStrategy.GLOBAL_USER,
        events_isolation=SimpleEventIsolation(),
    )
    dispatcher.message.register(handle_message)
    dispatcher.callback_query.register(handle_callback_query)
    return dispatcher
