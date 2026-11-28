import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import create_autospec

from bot.dispatcher import Dispatcher
from bot.sqlite_storage import SQLiteStorage
from bot.storage import OrderDraft
from bot.telegram_bot_api import TelegramAPIError, TelegramBotAPI


class DispatcherTest(unittest.TestCase):
    def setUp(self):
        self.api = create_autospec(TelegramBotAPI, instance=True, spec_set=True)
        self.storage = self.enterContext(closing(SQLiteStorage(Path(":memory:"))))
        self.dispatcher = Dispatcher(self.api, self.storage)
        self.user_id = 42
        self.draft = OrderDraft(pizza="pepperoni")
        self.storage.save(self.user_id, self.draft)
        self.update = {
            "update_id": 1,
            "callback_query": {
                "id": "pick-size",
                "from": {"id": self.user_id},
                "message": {"chat": {"id": -50}, "message_id": 12},
                "data": "medium",
            },
        }

    def test_failed_next_menu_keeps_previous_order_step(self):
        self.api.send_message.side_effect = OSError("temporary failure")

        with self.assertRaises(OSError):
            self.dispatcher.dispatch(self.update)

        self.assertEqual(self.storage.get(self.user_id), self.draft)
        self.api.delete_message.assert_not_called()

        self.api.send_message.side_effect = None
        self.dispatcher.dispatch(self.update)

        self.assertEqual(
            self.storage.get(self.user_id), OrderDraft(pizza="pepperoni", size="medium")
        )

    def test_failed_deletion_still_answers_callback_and_keeps_saved_choice(self):
        self.api.delete_message.side_effect = TelegramAPIError(
            "message already deleted"
        )

        with self.assertRaises(TelegramAPIError):
            self.dispatcher.dispatch(self.update)

        self.api.answer_callback_query.assert_called_once_with(
            callback_query_id="pick-size"
        )
        self.assertEqual(
            self.storage.get(self.user_id), OrderDraft(pizza="pepperoni", size="medium")
        )
