import unittest
from unittest.mock import call, create_autospec, patch

from bot.dispatcher import Dispatcher
from bot.long_polling import start_long_polling
from bot.telegram_bot_api import TelegramAPIError, TelegramBotAPI


class LongPollingTest(unittest.TestCase):
    def setUp(self):
        self.dispatcher = create_autospec(Dispatcher, instance=True, spec_set=True)
        self.api = create_autospec(TelegramBotAPI, instance=True, spec_set=True)

    def test_a_batch_cannot_move_offset_backwards(self):
        newer = {"update_id": 42}
        older = {"update_id": 40}
        self.api.get_updates.side_effect = [[newer, older], KeyboardInterrupt]

        with self.assertRaises(KeyboardInterrupt):
            start_long_polling(self.dispatcher, self.api)

        self.assertEqual(self.api.get_updates.call_args_list, [call(0), call(43)])
        self.assertEqual(
            self.dispatcher.dispatch.call_args_list, [call(newer), call(older)]
        )

    def test_empty_batch_and_failed_poll_keep_last_offset(self):
        update = {"update_id": 40}
        self.api.get_updates.side_effect = [
            [update],
            [],
            TelegramAPIError("temporary failure"),
            KeyboardInterrupt,
        ]

        with (
            patch("bot.long_polling.time.sleep") as sleep,
            self.assertLogs("bot.long_polling", "WARNING"),
            self.assertRaises(KeyboardInterrupt),
        ):
            start_long_polling(self.dispatcher, self.api)

        self.assertEqual(
            self.api.get_updates.call_args_list, [call(0), call(41), call(41), call(41)]
        )
        self.dispatcher.dispatch.assert_called_once_with(update)
        sleep.assert_called_once_with(5)
