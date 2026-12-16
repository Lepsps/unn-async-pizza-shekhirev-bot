import asyncio
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.dispatcher import Dispatcher
from bot.long_polling import start_long_polling
from bot.sqlite_storage import SQLiteStorage


def update(number, user_id):
    message = SimpleNamespace(
        text="/start",
        from_user=SimpleNamespace(id=user_id),
        chat=SimpleNamespace(id=-number),
    )
    return SimpleNamespace(update_id=number, message=message, callback_query=None)


class LongPollingTest(unittest.IsolatedAsyncioTestCase):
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

        bot = SimpleNamespace(get_updates=get_updates, send_message=send_message)
        storage = self.enterContext(closing(SQLiteStorage(Path(":memory:"))))
        dispatcher = Dispatcher(bot, storage)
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

    async def test_empty_batch_and_error_keep_highest_offset(self):
        bot = AsyncMock()
        dispatcher = AsyncMock()
        bot.get_updates.side_effect = [
            [update(42, 1), update(40, 1)],
            [],
            OSError(),
            asyncio.CancelledError(),
        ]
        with (
            patch("bot.long_polling.asyncio.sleep") as sleep,
            self.assertLogs("bot.long_polling", "WARNING"),
            self.assertRaises(asyncio.CancelledError),
        ):
            await start_long_polling(dispatcher, bot)
        self.assertEqual(
            [c.kwargs["offset"] for c in bot.get_updates.await_args_list],
            [0, 43, 43, 43],
        )
        sleep.assert_awaited_once_with(5)
