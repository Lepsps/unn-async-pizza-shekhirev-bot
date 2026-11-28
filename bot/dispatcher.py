from bot import pizza_menu
from bot.storage import OrderDraft, OrderStorage
from bot.telegram_bot_api import TelegramBotAPI


class Dispatcher:
    def __init__(self, api: TelegramBotAPI, storage: OrderStorage) -> None:
        self._api = api
        self._storage = storage

    def dispatch(self, update: dict) -> None:
        message = update.get("message")
        if message is not None:
            self._handle_message(message)
        elif (callback := update.get("callback_query")) is not None:
            self._handle_callback(callback)

    def _handle_message(self, message: dict) -> None:
        if message.get("text") != "/start":
            return
        sender = message.get("from")
        if sender is None:
            return
        self._api.send_message(
            chat_id=message["chat"]["id"],
            text="Выбери пиццу:",
            options=pizza_menu.PIZZAS,
        )
        self._storage.save(sender["id"], OrderDraft())

    def _handle_callback(self, callback: dict) -> None:
        message = callback.get("message")
        sender = callback.get("from")
        option = callback.get("data")
        if message is None or sender is None or not isinstance(option, str):
            return

        user_id = sender["id"]
        draft = self._storage.get(user_id)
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

        chat_id = message["chat"]["id"]
        self._api.send_message(chat_id=chat_id, text=text, options=options)
        if next_draft is None:
            self._storage.remove(user_id)
        else:
            self._storage.save(user_id, next_draft)
        try:
            self._api.delete_message(chat_id=chat_id, message_id=message["message_id"])
        finally:
            self._api.answer_callback_query(callback_query_id=callback["id"])
