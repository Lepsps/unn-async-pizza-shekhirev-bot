import asyncio
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock

from aiogram import Bot
from aiogram.types import Update

from bot.dispatcher import create_dispatcher
from bot.long_polling import start_long_polling
from bot.sqlite_storage import SQLiteStorage


def update(number, user_id, event_type="message"):
    return Update.model_validate(
        {
            "update_id": number,
            event_type: {
                "message_id": number,
                "date": 1700000000,
                "text": "/start",
                "from": {"id": user_id, "first_name": "Аня", "is_bot": False},
                "chat": {"id": -number, "type": "group"},
            },
        }
    )


class DispatcherTest(unittest.IsolatedAsyncioTestCase):
    async def test_registering_another_update_type(self):
        received = []

        async def handle_edit(message):
            received.append(message.message_id)

        storage = self.enterContext(closing(SQLiteStorage(Path(":memory:"))))
        dispatcher = create_dispatcher(storage)
        dispatcher.edited_message.register(handle_edit)
        self.assertCountEqual(
            dispatcher.resolve_used_update_types(),
            ["message", "callback_query", "edited_message"],
        )
        async with Bot(token="123456:test") as bot:
            bot.send_message = AsyncMock()
            await dispatcher.feed_update(bot, update(7, 1, "edited_message"))
            bot.send_message.assert_not_called()
        self.assertEqual(received, [7])

    async def test_poll_continues_while_users_are_busy(self):
        first, second, other = update(10, 1), update(11, 1), update(12, 2)
        polls = asyncio.Queue()
        started = asyncio.Queue()
        release = asyncio.Event()

        async def get_updates(**params):
            polls.put_nowait(params)
            if params["offset"] == 0:
                return [first, second, other]
            await asyncio.Event().wait()

        async def send_message(**params):
            started.put_nowait(params["chat_id"])
            await release.wait()

        bot = await self.enterAsyncContext(Bot(token="123456:test"))
        bot.get_updates = get_updates
        bot.send_message = send_message
        storage = self.enterContext(closing(SQLiteStorage(Path(":memory:"))))
        dispatcher = create_dispatcher(storage)
        task = asyncio.create_task(start_long_polling(dispatcher, bot))
        try:
            async with asyncio.timeout(1):
                params = await polls.get()
                self.assertEqual(params["offset"], 0)
                self.assertIn(params["timeout"], range(5, 61))
                self.assertIn(params["limit"], range(1, 101))
                self.assertCountEqual(
                    params["allowed_updates"], ["message", "callback_query"]
                )
                self.assertEqual((await polls.get())["offset"], 13)
                self.assertCountEqual(
                    [await started.get(), await started.get()], [-10, -12]
                )
                await asyncio.sleep(0)
                self.assertTrue(started.empty())
                self.assertTrue(polls.empty())
                release.set()
                self.assertEqual(await started.get(), -11)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
