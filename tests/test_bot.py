import tempfile
import unittest
from contextlib import closing
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.dispatcher import Dispatcher
from bot.sqlite_storage import SQLiteStorage

PIZZAS = {"margherita", "pepperoni", "four_cheese", "hawaiian", "napoletano"}
SIZES = {"small", "medium", "large"}
DRINKS = {"juice", "mors", "tea", "cola", "none"}


def message(text="/start", user=1, chat=-100):
    return SimpleNamespace(
        message=SimpleNamespace(
            text=text, from_user=SimpleNamespace(id=user), chat=SimpleNamespace(id=chat)
        ),
        callback_query=None,
    )


def callback(data, user=1, chat=-100):
    return SimpleNamespace(
        message=None,
        callback_query=SimpleNamespace(
            data=data,
            id="click",
            from_user=SimpleNamespace(id=user),
            message=SimpleNamespace(chat=SimpleNamespace(id=chat), message_id=3),
        ),
    )


class BotTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = AsyncMock()
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "orders.db"
        self.open_db()

    def open_db(self):
        self.storage = self.enterContext(closing(SQLiteStorage(self.path)))
        self.dispatcher = Dispatcher(self.bot, self.storage)

    async def step(self, update):
        self.bot.reset_mock()
        await self.dispatcher.dispatch(update)
        self.bot.send_message.assert_awaited_once()
        params = self.bot.send_message.await_args.kwargs
        self.assertTrue(params["text"].strip())
        if update.message:
            self.bot.delete_message.assert_not_called()
            self.bot.answer_callback_query.assert_not_called()
            self.assertEqual(params["chat_id"], update.message.chat.id)
        else:
            chat = update.callback_query.message.chat.id
            self.assertEqual(params["chat_id"], chat)
            self.bot.delete_message.assert_awaited_once_with(chat_id=chat, message_id=3)
            self.bot.answer_callback_query.assert_awaited_once_with(
                callback_query_id="click"
            )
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
                pizzas = self.labels(await self.step(message()), PIZZAS)
                sizes = self.labels(await self.step(callback(pizza)), SIZES)
                drinks = self.labels(await self.step(callback(size)), DRINKS)
                self.assertEqual(drinks["none"], "Без напитка")
                summary = await self.step(callback(drink))
                for label in (pizzas[pizza], sizes[size], drinks[drink]):
                    self.assertIn(label, summary["text"])

    async def test_order_survives_restart_and_change_of_chat(self):
        await self.step(message())
        await self.step(callback("napoletano"))
        await self.step(callback("large"))
        self.storage.close()
        self.open_db()
        summary = await self.step(callback("none", chat=550))
        for label in ("Неаполитанская", "Большая", "Без напитка"):
            self.assertIn(label, summary["text"])

    async def test_reset_and_unknown_input_are_isolated_by_user(self):
        await self.step(message())
        await self.step(message(user=2))
        await self.step(callback("pepperoni"))
        await self.step(callback("margherita", user=2))
        self.labels(await self.step(message()), PIZZAS)
        self.bot.reset_mock()
        for update in (
            message(" /start"),
            message("/start@bot"),
            message(None),
            callback("large"),
            callback("unknown"),
        ):
            await self.dispatcher.dispatch(update)
        self.assertEqual(self.bot.mock_calls, [])
        await self.step(callback("hawaiian"))
        await self.step(callback("medium"))
        summary = await self.step(callback("juice"))
        self.assertIn("Гавайская", summary["text"])
        self.assertNotIn("Пепперони", summary["text"])
        await self.step(callback("small", user=2))
        other = await self.step(callback("mors", user=2))
        self.assertIn("Маргарита", other["text"])
