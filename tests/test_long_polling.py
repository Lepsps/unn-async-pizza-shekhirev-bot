import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from bot.long_polling import start_long_polling


class LongPollingTest(unittest.IsolatedAsyncioTestCase):
    async def test_poll_requests_the_types_registered_on_the_dispatcher(self):
        dispatcher = Mock()
        dispatcher.resolve_used_update_types.return_value = ["edited_message"]
        bot = AsyncMock()
        bot.get_updates.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await start_long_polling(dispatcher, bot)
        self.assertEqual(
            bot.get_updates.await_args.kwargs["allowed_updates"], ["edited_message"]
        )

    async def test_empty_batch_and_error_keep_highest_offset(self):
        bot = AsyncMock()
        dispatcher = Mock(feed_update=AsyncMock())
        bot.get_updates.side_effect = [
            [SimpleNamespace(update_id=42), SimpleNamespace(update_id=40)],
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
