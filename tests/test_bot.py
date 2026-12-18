import tempfile
import unittest
from contextlib import closing
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.handlers.choose_drink import choose_drink
from bot.handlers.choose_pizza import choose_pizza
from bot.handlers.choose_size import choose_size
from bot.handlers.message import handle_message
from bot.sqlite_storage import SQLiteStorage

PIZZAS = {"margherita", "pepperoni", "four_cheese", "hawaiian", "napoletano"}
SIZES = {"small", "medium", "large"}
DRINKS = {"juice", "mors", "tea", "cola", "none"}


class BotTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = AsyncMock()
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "orders.db"
        self.open_db()

    def open_db(self):
        self.storage = self.enterContext(closing(SQLiteStorage(self.path)))

    async def start(self, user=1, chat=-100):
        self.bot.reset_mock()
        message = SimpleNamespace(
            text="/start",
            from_user=SimpleNamespace(id=user),
            chat=SimpleNamespace(id=chat),
        )
        await handle_message(message, self.bot, self.storage)
        self.bot.delete_message.assert_not_called()
        self.bot.answer_callback_query.assert_not_called()
        return self.sent_message(chat)

    async def choose(self, handler, data, user=1, chat=-100):
        self.bot.reset_mock()
        callback = SimpleNamespace(
            data=data,
            id="click",
            from_user=SimpleNamespace(id=user),
            message=SimpleNamespace(chat=SimpleNamespace(id=chat), message_id=3),
        )
        await handler(callback, self.bot, self.storage)
        self.bot.delete_message.assert_awaited_once_with(chat_id=chat, message_id=3)
        self.bot.answer_callback_query.assert_awaited_once_with(
            callback_query_id="click"
        )
        return self.sent_message(chat)

    def sent_message(self, chat):
        self.bot.send_message.assert_awaited_once()
        params = self.bot.send_message.await_args.kwargs
        self.assertTrue(params["text"].strip())
        self.assertEqual(params["chat_id"], chat)
        return params

    def labels(self, params, expected):
        rows = params["reply_markup"]["inline_keyboard"]
        buttons = [button for row in rows for button in row]
        labels = {button["callback_data"]: button["text"] for button in buttons}
        self.assertEqual(len(buttons), len(expected))
        self.assertEqual(labels.keys(), expected)
        self.assertTrue(all(label.strip() for label in labels.values()))
        return labels

    async def test_all_75_orders_use_their_button_labels(self):
        for pizza, size, drink in product(PIZZAS, SIZES, DRINKS):
            with self.subTest(pizza=pizza, size=size, drink=drink):
                pizzas = self.labels(await self.start(), PIZZAS)
                sizes = self.labels(await self.choose(choose_pizza, pizza), SIZES)
                drinks = self.labels(await self.choose(choose_size, size), DRINKS)
                self.assertEqual(drinks["none"], "Без напитка")
                summary = await self.choose(choose_drink, drink)
                for label in (pizzas[pizza], sizes[size], drinks[drink]):
                    self.assertIn(label, summary["text"])

    async def test_order_survives_restart_and_change_of_chat(self):
        await self.start()
        await self.choose(choose_pizza, "napoletano")
        await self.choose(choose_size, "large")
        self.storage.close()
        self.open_db()
        summary = await self.choose(choose_drink, "none", chat=550)
        for label in ("Неаполитанская", "Большая", "Без напитка"):
            self.assertIn(label, summary["text"])

    async def test_reset_and_out_of_order_choices_are_isolated_by_user(self):
        await self.start()
        await self.start(user=2)
        await self.choose(choose_pizza, "pepperoni")
        await self.choose(choose_pizza, "margherita", user=2)
        self.labels(await self.start(), PIZZAS)
        self.bot.reset_mock()
        for text in (" /start", "/start@bot", None):
            message = SimpleNamespace(text=text, from_user=SimpleNamespace(id=1))
            await handle_message(message, self.bot, self.storage)
        for handler, option in ((choose_size, "large"), (choose_drink, "tea")):
            callback = SimpleNamespace(
                data=option, from_user=SimpleNamespace(id=1), message=SimpleNamespace()
            )
            await handler(callback, self.bot, self.storage)
        self.assertEqual(self.bot.mock_calls, [])
        await self.choose(choose_pizza, "hawaiian")
        await self.choose(choose_size, "medium")
        summary = await self.choose(choose_drink, "juice")
        self.assertIn("Гавайская", summary["text"])
        self.assertNotIn("Пепперони", summary["text"])
        await self.choose(choose_size, "small", user=2)
        other = await self.choose(choose_drink, "mors", user=2)
        self.assertIn("Маргарита", other["text"])
