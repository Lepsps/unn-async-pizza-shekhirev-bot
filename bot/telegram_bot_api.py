import json
import urllib.parse
import urllib.request

from bot.pizza_menu import keyboard


class TelegramAPIError(Exception):
    pass


class TelegramBotAPI:
    def __init__(self, token: str, base_url: str) -> None:
        self._url = f"{base_url.rstrip('/')}/bot{token}"

    def get_updates(self, offset: int) -> list[dict]:
        return self._request(
            "getUpdates",
            offset=offset,
            timeout=30,
            limit=10,
            allowed_updates=json.dumps(["message", "callback_query"]),
        )["result"]

    def send_message(
        self, *, chat_id: int, text: str, options: dict[str, str] | None = None
    ) -> None:
        params: dict[str, object] = {"chat_id": chat_id, "text": text}
        if options is not None:
            params["reply_markup"] = json.dumps(keyboard(options), ensure_ascii=False)
        self._request("sendMessage", **params)

    def delete_message(self, *, chat_id: int, message_id: int) -> None:
        self._request("deleteMessage", chat_id=chat_id, message_id=message_id)

    def answer_callback_query(self, *, callback_query_id: str) -> None:
        self._request("answerCallbackQuery", callback_query_id=callback_query_id)

    def _request(self, method: str, **params: object) -> dict:
        data = urllib.parse.urlencode(params).encode()
        request = urllib.request.Request(
            f"{self._url}/{method}", data=data, method="POST"
        )
        with urllib.request.urlopen(request, timeout=40) as response:
            payload = json.load(response)
        if not payload["ok"]:
            raise TelegramAPIError(f"{method} вернул ошибку")
        return payload
