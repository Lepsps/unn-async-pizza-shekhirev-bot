import io
import json
import os
import tempfile
import unittest
from contextlib import chdir
from itertools import product
from unittest.mock import patch
from urllib.parse import parse_qsl

TOKEN = "test-token"
BASE_URL = "http://telegram.test/proxy"
CHAT_ID = -1001234567890
USER_ID = 12345678901

PIZZAS = {"margherita", "pepperoni", "four_cheese", "hawaiian", "napoletano"}
SIZES = {"small", "medium", "large"}
DRINKS = {"juice", "mors", "tea", "cola", "none"}


def message(update_id, text, user_id=USER_ID, chat_id=CHAT_ID):
    return {
        "update_id": update_id,
        "message": {"text": text, "from": {"id": user_id}, "chat": {"id": chat_id}},
    }


def callback(update_id, option, user_id=USER_ID, chat_id=CHAT_ID):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"callback-{update_id}",
            "data": option,
            "from": {"id": user_id},
            "message": {
                "message_id": update_id * 10,
                "chat": {"id": chat_id},
                "from": {"id": 42, "is_bot": True},
            },
        },
    }


class FakeTelegram:
    def __init__(self, test, batches, base_url, fail_send_once):
        self.test = test
        self.batches = iter(batches)
        self.base_url = base_url or "https://api.telegram.org"
        self.fail_send_once = fail_send_once
        self.polls = []
        self.actions = []

    def open(self, request, *, timeout):
        self.test.assertEqual(request.get_method(), "POST")
        base, method = request.full_url.rsplit("/", 1)
        self.test.assertEqual(base, f"{self.base_url}/bot{TOKEN}")
        self.test.assertIsNotNone(timeout)
        params = dict(parse_qsl(request.data.decode()))
        if method == "getUpdates":
            self.polls.append(params)
            try:
                result = next(self.batches)
            except StopIteration:
                raise KeyboardInterrupt from None
        else:
            if method == "sendMessage" and self.fail_send_once:
                self.fail_send_once = False
                raise OSError("temporary network error")
            self.actions.append((method, params))
            result = True
        return io.BytesIO(json.dumps({"ok": True, "result": result}).encode())


class BotTest(unittest.TestCase):
    def setUp(self):
        self.workdir = self.enterContext(tempfile.TemporaryDirectory())

    def run_bot(self, *batches, base_url=BASE_URL, fail_send_once=False):
        api = FakeTelegram(self, batches, base_url, fail_send_once)
        config = {"TELEGRAM_TOKEN": TOKEN}
        if base_url is not None:
            config["TELEGRAM_BASE_URL"] = base_url + "/"
        with chdir(self.workdir), patch.dict(os.environ, config, clear=True):
            from bot.__main__ import main

            with patch("urllib.request.urlopen", api.open):
                main()
        return api

    def menu(self, params, expected_options):
        self.assertTrue(params["text"].strip())
        rows = json.loads(params["reply_markup"])["inline_keyboard"]
        buttons = [button for row in rows for button in row]
        labels = {button["callback_data"]: button["text"] for button in buttons}
        self.assertEqual(len(buttons), len(expected_options))
        self.assertEqual(labels.keys(), expected_options)
        self.assertTrue(all(label.strip() for label in labels.values()))
        return labels

    def selection_response(self, calls, update):
        self.assertCountEqual(
            [method for method, _ in calls],
            ["sendMessage", "deleteMessage", "answerCallbackQuery"],
        )
        requests = dict(calls)
        click = update["callback_query"]
        chat_id = str(click["message"]["chat"]["id"])
        self.assertEqual(
            requests["deleteMessage"],
            {"chat_id": chat_id, "message_id": str(click["message"]["message_id"])},
        )
        self.assertEqual(
            requests["answerCallbackQuery"], {"callback_query_id": click["id"]}
        )
        self.assertEqual(requests["sendMessage"]["chat_id"], chat_id)
        return requests["sendMessage"]

    def test_exact_start_and_polling_contract(self):
        api = self.run_bot(
            [message(10, "/start@pizza_bot"), message(11, " /start")],
            [message(12, "/start")],
        )
        self.assertEqual([int(poll["offset"]) for poll in api.polls], [0, 12, 13])
        for poll in api.polls:
            self.assertIn(int(poll["timeout"]), range(5, 61))
            self.assertIn(int(poll["limit"]), range(1, 101))
            self.assertCountEqual(
                json.loads(poll["allowed_updates"]), ["message", "callback_query"]
            )
        [(method, params)] = api.actions
        self.assertEqual(method, "sendMessage")
        self.assertEqual(params["chat_id"], str(CHAT_ID))
        self.menu(params, PIZZAS)

    def test_order_resumes_after_reopening_database(self):
        pizza = callback(21, "napoletano")
        size = callback(22, "large")
        drink = callback(23, "none", chat_id=550)
        before_restart = self.run_bot([message(20, "/start"), pizza, size])
        pizzas = self.menu(before_restart.actions[0][1], PIZZAS)
        sizes = self.menu(
            self.selection_response(before_restart.actions[1:4], pizza), SIZES
        )
        drinks = self.menu(
            self.selection_response(before_restart.actions[4:], size), DRINKS
        )
        self.assertEqual(drinks["none"], "Без напитка")

        after_restart = self.run_bot([drink])
        summary = self.selection_response(after_restart.actions, drink)["text"]
        for label in (pizzas["napoletano"], sizes["large"], drinks["none"]):
            self.assertIn(label, summary)

    def test_all_75_orders_use_their_button_labels(self):
        combinations = list(product(sorted(PIZZAS), sorted(SIZES), sorted(DRINKS)))
        batches = []
        for index, (pizza, size, drink) in enumerate(combinations):
            first = index * 4 + 1
            batches.append(
                [
                    message(first, "/start"),
                    callback(first + 1, pizza),
                    callback(first + 2, size),
                    callback(first + 3, drink),
                ]
            )
        api = self.run_bot(*batches)
        self.assertEqual(len(api.actions), 75 * 10)
        self.assertEqual(int(api.polls[-1]["offset"]), 301)

        for index, (pizza, size, drink) in enumerate(combinations):
            with self.subTest(pizza=pizza, size=size, drink=drink):
                start = index * 10
                start_call, *selections = api.actions[start : start + 10]
                choose_pizza, choose_size, choose_drink = batches[index][1:]
                pizzas = self.menu(start_call[1], PIZZAS)
                sizes = self.menu(
                    self.selection_response(selections[:3], choose_pizza), SIZES
                )
                drinks = self.menu(
                    self.selection_response(selections[3:6], choose_size), DRINKS
                )
                summary = self.selection_response(selections[6:], choose_drink)["text"]
                for label in (pizzas[pizza], sizes[size], drinks[drink]):
                    self.assertIn(label, summary)

    def test_reset_and_unknown_input_do_not_change_another_users_order(self):
        other_user = USER_ID + 1
        other_pizza = callback(34, "margherita", other_user)
        other_size = callback(37, "medium", other_user)
        other_drink = callback(38, "mors", other_user)
        original_pizza = callback(32, "pepperoni")
        api = self.run_bot(
            [
                message(30, "/start"),
                message(31, "/start", other_user),
                original_pizza,
                callback(33, "large", other_user),
                other_pizza,
                message(35, "/start"),
                callback(36, "large"),
                other_size,
                other_drink,
                callback(39, "mors", other_user),
            ],
            [callback(40, "unexpected")],
        )
        start, other_start, *responses = api.actions
        self.assertEqual(start[0], "sendMessage")
        self.assertEqual(other_start[0], "sendMessage")
        self.menu(self.selection_response(responses[:3], original_pizza), SIZES)
        self.menu(self.selection_response(responses[3:6], other_pizza), SIZES)
        reset_method, reset_menu = responses[6]
        self.assertEqual(reset_method, "sendMessage")
        self.menu(reset_menu, PIZZAS)
        self.menu(self.selection_response(responses[7:10], other_size), DRINKS)
        summary = self.selection_response(responses[10:], other_drink)["text"]
        for label in ("Маргарита", "Средняя", "Морс"):
            self.assertIn(label, summary)

    def test_failed_send_retries_update_using_default_api_url(self):
        start = message(42, "/start")
        with (
            self.assertLogs("bot.long_polling", "WARNING"),
            patch("bot.long_polling.time.sleep"),
        ):
            api = self.run_bot(
                [message(41, "Привет"), start],
                [start],
                base_url=None,
                fail_send_once=True,
            )
        self.assertEqual([int(poll["offset"]) for poll in api.polls], [0, 42, 43])
        [(method, params)] = api.actions
        self.assertEqual(method, "sendMessage")
        self.menu(params, PIZZAS)

    def test_missing_token_stops_before_calling_api(self):
        from bot.__main__ import main

        with (
            patch.dict(os.environ, {}, clear=True),
            patch("urllib.request.urlopen") as open_url,
            self.assertRaisesRegex(SystemExit, "TELEGRAM_TOKEN"),
        ):
            main()
        open_url.assert_not_called()
