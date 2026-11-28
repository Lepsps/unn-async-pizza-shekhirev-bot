import json
import logging
import time

from bot.dispatcher import Dispatcher
from bot.telegram_bot_api import TelegramAPIError, TelegramBotAPI

logger = logging.getLogger(__name__)
RETRY_DELAY = 5


def start_long_polling(dispatcher: Dispatcher, api: TelegramBotAPI) -> None:
    offset = 0
    while True:
        try:
            for update in api.get_updates(offset):
                dispatcher.dispatch(update)
                offset = max(offset, update["update_id"] + 1)
        except (OSError, TelegramAPIError, json.JSONDecodeError) as error:
            logger.warning(
                "Ошибка Bot API (%s). Повтор через %s с.",
                type(error).__name__,
                RETRY_DELAY,
            )
            time.sleep(RETRY_DELAY)
