from aiogram import Dispatcher, F
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.fsm.strategy import FSMStrategy

from bot.handlers.choose_drink import choose_drink
from bot.handlers.choose_pizza import choose_pizza
from bot.handlers.choose_size import choose_size
from bot.handlers.message import handle_message
from bot.pizza_menu import DRINKS, PIZZAS, SIZES
from bot.storage import OrderStorage


def create_dispatcher(order_storage: OrderStorage) -> Dispatcher:
    dispatcher = Dispatcher(
        order_storage=order_storage,
        fsm_strategy=FSMStrategy.GLOBAL_USER,
        events_isolation=SimpleEventIsolation(),
    )
    dispatcher.message.register(handle_message)
    dispatcher.callback_query.register(choose_pizza, F.data.in_(PIZZAS))
    dispatcher.callback_query.register(choose_size, F.data.in_(SIZES))
    dispatcher.callback_query.register(choose_drink, F.data.in_(DRINKS))
    return dispatcher
