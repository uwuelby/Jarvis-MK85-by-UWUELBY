import logging

from .offers import OFFERS_DB, generate_commercial_proposal

logging.basicConfig(level=logging.INFO)


class LeadBotHandler:
    """Bot for collecting leads and initial briefing."""

    @staticmethod
    def process_lead(user_data: dict) -> str:
        name = user_data.get("name", "Заказчик")
        task = user_data.get("task", "Не указано")
        budget = user_data.get("budget", "Не определен")

        return (
            f"📥 **Новая заявка с сайта/бота!**\n\n"
            f"👤 **Имя:** {name}\n"
            f"📝 **Задача:** {task}\n"
            f"💰 **Бюджет:** {budget}\n\n"
            "⚡ *Данные переданы менеджеру в обработку.*"
        )


class SalesBotHandler:
    """Bot for interactive sales and commercial proposal generation."""

    @staticmethod
    def get_catalog() -> str:
        text = "🛍 **Каталог готовых цифровых решений:**\n\n"
        for key, value in OFFERS_DB.items():
            text += f"🔹 **{value['title']}** (код: `{key}`)\n"
            for pkg_name, details in value["packages"].items():
                text += f"   • {pkg_name}: ${details['price']} ({details['days']} дн.)\n"
        text += "\nЗапросить КП: `/kp <код> <пакет>`"
        return text


class AutoresponderBotHandler:
    """FAQ auto-responder and AI-like assistant for basic customer questions."""

    FAQ = {
        "сроки": "Сроки разработки составляют от 2 до 7 рабочих дней.",
        "оплата": "Работаем по этапам или через сервисы безопасной сделки.",
        "гарантия": "30 дней бесплатной технической поддержки включены в каждый пакет.",
    }

    @staticmethod
    def answer_faq(query: str) -> str:
        query_lower = (query or "").lower()
        for key, answer in AutoresponderBotHandler.FAQ.items():
            if key in query_lower:
                return f"🤖 {answer}"
        return "🤖 Передаю ваш вопрос специалисту. Ответим в течение 15 минут!"
