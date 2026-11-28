PIZZAS = {
    "margherita": "Маргарита",
    "pepperoni": "Пепперони",
    "four_cheese": "Четыре сыра",
    "hawaiian": "Гавайская",
    "napoletano": "Неаполитанская",
}

SIZES = {
    "small": "Маленькая",
    "medium": "Средняя",
    "large": "Большая",
}

DRINKS = {
    "juice": "Сок",
    "mors": "Морс",
    "tea": "Чай",
    "cola": "Кола",
    "none": "Без напитка",
}


def keyboard(options: dict[str, str]) -> dict:
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": option_id}]
            for option_id, label in options.items()
        ]
    }


def format_order_summary(pizza: str, size: str, drink: str) -> str:
    return (
        "Заказ принят!\n"
        f"Пицца: {PIZZAS[pizza]}\n"
        f"Размер: {SIZES[size]}\n"
        f"Напиток: {DRINKS[drink]}"
    )
