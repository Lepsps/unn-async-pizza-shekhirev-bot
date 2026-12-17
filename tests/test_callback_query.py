import asyncio
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.handlers.callback_query import handle_callback_query
from bot.sqlite_storage import SQLiteStorage
from bot.storage import OrderDraft


class CallbackQueryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = AsyncMock()
        self.storage = self.enterContext(closing(SQLiteStorage(Path(":memory:"))))
        self.draft = OrderDraft(pizza="pepperoni")
        self.storage.save(42, self.draft)
        self.callback = SimpleNamespace(
            id="pick-size",
            from_user=SimpleNamespace(id=42),
            message=SimpleNamespace(chat=SimpleNamespace(id=-50), message_id=12),
            data="medium",
        )

    async def test_all_three_calls_start_before_any_response(self):
        started = asyncio.Queue()
        release = asyncio.Event()

        async def hold(**params):
            started.put_nowait(params)
            await release.wait()

        self.bot.send_message.side_effect = hold
        self.bot.delete_message.side_effect = hold
        self.bot.answer_callback_query.side_effect = hold
        async with asyncio.timeout(1):
            task = asyncio.create_task(
                handle_callback_query(self.callback, self.bot, self.storage)
            )
            try:
                for _ in range(3):
                    await started.get()
                self.assertFalse(task.done())
            finally:
                release.set()
                await task
        self.bot.send_message.assert_awaited_once()
        self.bot.delete_message.assert_awaited_once_with(chat_id=-50, message_id=12)
        self.bot.answer_callback_query.assert_awaited_once_with(
            callback_query_id="pick-size"
        )

    async def test_failed_next_menu_keeps_previous_order_step(self):
        self.bot.send_message.side_effect = OSError()
        with self.assertRaises(OSError):
            await handle_callback_query(self.callback, self.bot, self.storage)
        self.assertEqual(self.storage.get(42), self.draft)
        self.bot.delete_message.assert_awaited_once()
        self.bot.answer_callback_query.assert_awaited_once()

    async def test_failed_deletion_still_answers_and_saves_choice(self):
        self.bot.delete_message.side_effect = OSError()
        with self.assertRaises(OSError):
            await handle_callback_query(self.callback, self.bot, self.storage)
        self.bot.answer_callback_query.assert_awaited_once()
        self.assertEqual(
            self.storage.get(42), OrderDraft(pizza="pepperoni", size="medium")
        )
