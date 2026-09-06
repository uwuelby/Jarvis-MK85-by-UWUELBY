from __future__ import annotations

from typing import Dict, List, Tuple

OFFERS_DB = {
    "bot_dev": {
        "title": "Разработка Telegram-бота для бизнеса",
        "packages": {
            "Lite": {"price": 75, "days": 2, "features": ["Прием заявок", "Кнопки и меню", "Уведомления в админку"]},
            "Standard": {"price": 180, "days": 4, "features": ["База данных SQLite/PostgreSQL", "Админ-панель", "Сбор аналитики"]},
            "Enterprise": {"price": 350, "days": 7, "features": ["Интеграция с CRM/1C", "Платежные шлюзы", "ИИ-консультант"]},
        },
    },
    "automation": {
        "title": "Парсинг данных и автоматизация процессов",
        "packages": {
            "Basic": {"price": 60, "days": 1, "features": ["Парсинг 1 сайта в Excel/CSV", "Фильтрация данных"]},
            "Pro": {"price": 150, "days": 3, "features": ["Регулярный авто-мониторинг", "Уведомления в Telegram", "Обход анти-бот систем"]},
        },
    },
    "ai_integration": {
        "title": "AI- и микро-SaaS интеграции",
        "packages": {
            "Starter": {"price": 120, "days": 3, "features": ["LLM-чат для клиентов", "Шаблоны ответов", "База знаний"]},
            "Growth": {"price": 280, "days": 5, "features": ["Автообработка документов", "AI-ассистент для продаж", "Сценарии маршрутизации"]},
        },
    },
}

SERVICE_PACKAGES = {
    "landing": {
        "name": "Landing Page",
        "base_hours": 10,
        "base_price": 450,
        "description": "Одностраничный сайт/лендинг под продажу услуги или продукта.",
    },
    "mini_app": {
        "name": "Mini App / Automations",
        "base_hours": 16,
        "base_price": 700,
        "description": "Мини-приложение, автоматизация, форма сбора заявок или CRM-автоподписка.",
    },
    "crm": {
        "name": "CRM / Lead Flow",
        "base_hours": 20,
        "base_price": 900,
        "description": "Воронка лидов, обработка заявок, Telegram/Email интеграции.",
    },
    "consulting": {
        "name": "Consulting / Audit",
        "base_hours": 4,
        "base_price": 200,
        "description": "Консультация по стратегии, структуре сервиса или автоматизации.",
    },
}


def _match_package(task: str) -> Dict[str, object]:
    lower = task.lower()
    if any(token in lower for token in ["landing", "лендинг", "сайт", "website", "sales page"]):
        return SERVICE_PACKAGES["landing"]
    if any(token in lower for token in ["crm", "lead", "заявки", "telegram", "automation", "автоматизация"]):
        return SERVICE_PACKAGES["crm"]
    if any(token in lower for token in ["app", "bot", "webapp", "мини-приложение", "сервис"]):
        return SERVICE_PACKAGES["mini_app"]
    if any(token in lower for token in ["audit", "консультация", "strategy", "стратегия"]):
        return SERVICE_PACKAGES["consulting"]
    return SERVICE_PACKAGES["mini_app"]


def package_recommendation(task: str) -> Dict[str, object]:
    pkg = _match_package(task)
    return {
        "package": pkg["name"],
        "base_hours": pkg["base_hours"],
        "base_price": pkg["base_price"],
        "description": pkg["description"],
    }


def generate_offer(task: str, rate_per_hour: float = 35.0, currency: str = "USD", urgency: str = "normal") -> str:
    task = (task or "Нужна цифровая услуга").strip()
    pkg = package_recommendation(task)
    hours = int(pkg["base_hours"])
    base_price = float(pkg["base_price"])
    multiplier = 1.2 if urgency.lower() in {"high", "срочно", "urgent"} else 1.0
    price = round(base_price * multiplier, 2)
    total = round(hours * rate_per_hour, 2)
    delta = round(max(total - price, 0), 2)

    return (
        "Здравствуйте!\n\n"
        f"Я могу помочь с задачей: {task}\n\n"
        f"Рекомендованный пакет: {pkg['package']}\n"
        f"Объём: {hours} часов / {pkg['description']}\n\n"
        f"Базовая оценка: {currency} {price} \n"
        f"Если считать по ставке {currency} {rate_per_hour}/час, ориентир по времени: {currency} {total} \n"
        f"Финальный диапазон: {currency} {price}–{currency} {round(price + delta, 2)}\n\n"
        "Шаги: 1) согласование ТЗ, 2) разработка, 3) тест и отдача, 4) сопровождение 2 недели.\n\n"
        "Если вас устраивает такой формат, я готов начать сразу и выслать план работ."
    )


def generate_lead_capture_message(task: str, contact_hint: str = "Telegram / email / WhatsApp") -> str:
    pkg = package_recommendation(task)
    return (
        "Новая заявка\n\n"
        f"Задача: {task}\n"
        f"Рекомендованный пакет: {pkg['package']}\n"
        f"Бюджетный ориентир: ${pkg['base_price']}+\n\n"
        "Напишите, пожалуйста, как лучше с вами связаться: "
        f"{contact_hint}."
    )


def offer_variants(task: str) -> List[str]:
    return [
        generate_offer(task, rate_per_hour=25.0),
        generate_offer(task, rate_per_hour=35.0),
        generate_offer(task, rate_per_hour=45.0),
    ]


def generate_commercial_proposal(category: str, package_name: str, client_name: str = "Клиент") -> str:
    """Generate a ready-to-send commercial proposal for Telegram sales flow."""
    offer = OFFERS_DB.get(category)
    if not offer or package_name not in offer["packages"]:
        return "Ошибка: Указанный пакет или категория не найдены."

    pkg = offer["packages"][package_name]
    kp_text = (
        f"📄 **Коммерческое предложение для {client_name}**\n\n"
        f"🎯 **Услуга:** {offer['title']}\n"
        f"📦 **Пакет:** {package_name}\n"
        f"⏱ **Срок выполнения:** {pkg['days']} дн.\n"
        f"💵 **Стоимость:** ${pkg['price']}\n\n"
        "✅ **Что входит в стоимость:**\n"
    )
    for feat in pkg["features"]:
        kp_text += f"  • {feat}\n"

    kp_text += (
        "\n🔒 *Работаем по четкому ТЗ без скрытых платежей.*\n"
        "Для начала работы выберите удобный способ связи или подтвердите заказ."
    )
    return kp_text
