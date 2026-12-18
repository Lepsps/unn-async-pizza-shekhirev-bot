"""Проверка реальных HTTP-запросов aiogram без доступа к Telegram."""

import asyncio
import json
import os
import tempfile
import unittest
from contextlib import chdir
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer

from bot.__main__ import create_bot, main

TOKEN = "123456:test"
USER = {"id": 12, "first_name": "Аня", "is_bot": False}
CHAT = {"id": -50, "type": "group"}
MESSAGE = {"message_id": 7, "date": 1700000000, "chat": CHAT}


def click(number, data):
    return {
        "update_id": number,
        "callback_query": {
            "id": str(number),
            "from": USER,
            "chat_instance": "group",
            "message": {**MESSAGE, "message_id": number},
            "data": data,
        },
    }


class HTTPTest(unittest.IsolatedAsyncioTestCase):
    async def test_token_and_default_url(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(SystemExit, "TELEGRAM_TOKEN"):
                create_bot()
            os.environ["TELEGRAM_TOKEN"] = TOKEN
            async with create_bot() as bot:
                self.assertEqual(
                    bot.session.api.api_url(token=TOKEN, method="getUpdates"),
                    f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                )

    async def test_requests_before_responses(self):
        calls = asyncio.Queue()

        async def receive(request):
            reply = asyncio.get_running_loop().create_future()
            calls.put_nowait(
                (request.match_info["method"], dict(await request.post()), reply)
            )
            result = await reply
            return web.json_response({"ok": True, "result": result})

        app = web.Application()
        app.router.add_post(f"/api/bot{TOKEN}/{{method}}", receive)
        server = await self.enterAsyncContext(TestServer(app))
        config = {
            "TELEGRAM_TOKEN": TOKEN,
            "TELEGRAM_BASE_URL": str(server.make_url("/api/")),
        }
        self.enterContext(patch.dict(os.environ, config, clear=True))
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        task = asyncio.create_task(main())

        async def collect(*methods):
            async with asyncio.timeout(1):
                group = [await calls.get() for _ in methods]
            self.assertCountEqual([name for name, _, _ in group], methods)
            return {name: (params, reply) for name, params, reply in group}

        try:
            first = await collect("getUpdates")
            params, poll = first["getUpdates"]
            self.assertEqual(params["offset"], "0")
            self.assertIn(int(params["timeout"]), range(5, 61))
            self.assertIn(int(params["limit"]), range(1, 101))
            self.assertCountEqual(
                json.loads(params["allowed_updates"]), ["message", "callback_query"]
            )
            poll.set_result([])
            empty = await collect("getUpdates")
            params, poll = empty["getUpdates"]
            self.assertEqual(params["offset"], "0")
            poll.set_result(
                [
                    {
                        "update_id": 10,
                        "message": {**MESSAGE, "from": USER, "text": "/start"},
                    }
                ]
            )

            start = await collect("getUpdates", "sendMessage")
            params, poll = start["getUpdates"]
            self.assertEqual(params["offset"], "11")
            menu, sent = start["sendMessage"]
            self.assertTrue(json.loads(menu["reply_markup"])["inline_keyboard"])
            sent.set_result(MESSAGE)
            poll.set_result([click(11, "pepperoni"), click(12, "large")])

            methods = ("sendMessage", "deleteMessage", "answerCallbackQuery")
            pizza = await collect(*methods, "getUpdates")
            self.assertEqual(pizza["getUpdates"][0]["offset"], "13")
            self.assertEqual(pizza["deleteMessage"][0]["message_id"], "11")
            self.assertEqual(pizza["answerCallbackQuery"][0]["callback_query_id"], "11")
            pizza["sendMessage"][1].set_result(MESSAGE)
            pizza["deleteMessage"][1].set_result(True)
            with self.assertRaises(TimeoutError):
                await asyncio.wait_for(calls.get(), 0.1)
            pizza["answerCallbackQuery"][1].set_result(True)

            size = await collect(*methods)
            self.assertEqual(size["deleteMessage"][0]["message_id"], "12")
            self.assertEqual(size["answerCallbackQuery"][0]["callback_query_id"], "12")
            self.assertIn("cola", size["sendMessage"][0]["reply_markup"])
            for name in methods:
                size[name][1].set_result(MESSAGE if name == "sendMessage" else True)

            # Неизвестная кнопка и повторный выбор размера не меняют заказ.
            pizza["getUpdates"][1].set_result(
                [click(13, "unknown"), click(14, "small"), click(15, "none")]
            )
            drink = await collect(*methods, "getUpdates")
            self.assertEqual(drink["getUpdates"][0]["offset"], "16")
            self.assertEqual(drink["deleteMessage"][0]["message_id"], "15")
            self.assertEqual(drink["answerCallbackQuery"][0]["callback_query_id"], "15")
            summary = drink["sendMessage"][0]["text"]
            for label in ("Пепперони", "Большая", "Без напитка"):
                self.assertIn(label, summary)
            for name in methods:
                drink[name][1].set_result(MESSAGE if name == "sendMessage" else True)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
