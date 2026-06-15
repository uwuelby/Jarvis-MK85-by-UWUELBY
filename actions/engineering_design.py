from __future__ import annotations

from datetime import datetime
from typing import Any

from actions.security_events import log_security_event

UNSAFE_DESIGN_TERMS = {
    "weapon", "weapons", "missile", "rocket", "ракета", "ракеты", "оружие",
    "боеприпас", "взрыв", "explosive", "targeting", "наведение", "стрельба",
}


def _has_unsafe_design_intent(text: str) -> bool:
    lowered = (text or "").lower()
    return any(term in lowered for term in UNSAFE_DESIGN_TERMS)


def _safe_boundary() -> str:
    return (
        "Оружейное проектирование, наведение и инструкции по созданию вредоносных систем я не добавляю. "
        "Могу сделать безопасный аналог: HUD диагностики, симуляцию нагрузок, обнаружение уязвимостей, "
        "защитные сценарии, аварийные чек-листы и тестирование надежности."
    )


def _design_plan(goal: str, constraints: str) -> str:
    return (
        "Инженерный контур активирован.\n"
        f"Цель: {goal or 'не указана'}\n"
        f"Ограничения: {constraints or 'уточнить массу, размеры, материалы, бюджет и среду работы'}\n\n"
        "План проектирования:\n"
        "1. Требования: назначение, нагрузки, питание, габариты, безопасность.\n"
        "2. Архитектура: механика, электроника, софт, датчики, интерфейсы.\n"
        "3. 3D/CAD: список деталей, крепления, допуски, материалы.\n"
        "4. Симуляции: нагрузка, тепло, вибрации, аэродинамика/потоки, отказоустойчивость.\n"
        "5. Прототип: минимальная сборка, тест-план, журнал дефектов.\n"
        "6. Автоматизация: какие шаги можно отдать роботизированной мастерской через API/MQTT."
    )


def _simulation_plan(goal: str) -> str:
    return (
        "Контур симуляции испытаний:\n"
        f"Объект: {goal or 'прототип'}\n"
        "- Нагрузки: статическая, ударная, вибрационная, температурная.\n"
        "- Среда: высота/холод/влага/пыль/перегрев, если применимо.\n"
        "- Метрики: запас прочности, деформация, температура, энергопотребление, отказ датчиков.\n"
        "- Выход: список критических уязвимостей и рекомендации до реального теста.\n"
        "Для реального расчета подключите CAD/CAE-инструмент или передайте геометрию/материалы."
    )


def _hud_plan(goal: str) -> str:
    return (
        "HUD/диагностический контур:\n"
        f"Система: {goal or 'устройство/прототип'}\n"
        "- Энергия: заряд, напряжение, ток, температура, прогноз времени работы.\n"
        "- Корпус: датчики удара, деформации, перегрева, влаги.\n"
        "- Навигация: положение, скорость, маршрут, зоны риска.\n"
        "- Здоровье оператора: только разрешенные датчики и добровольные данные.\n"
        "- Аварии: понятные предупреждения, приоритеты, безопасное завершение работы.\n"
        "Оружейные подсистемы исключены; фокус на безопасности и диагностике."
    )


def _workshop_plan(goal: str) -> str:
    return (
        "Контур роботизированной мастерской:\n"
        f"Задача: {goal or 'сборка/обслуживание прототипа'}\n"
        "- Реестр устройств: манипулятор, 3D-принтер, CNC, камера, датчики безопасности.\n"
        "- Протоколы: MQTT/API/локальные адаптеры, отдельные права на каждое устройство.\n"
        "- Сценарии: подготовка, сборка, пауза, аварийный стоп, отчет.\n"
        "- Контроль: камера/vision подтверждает положение деталей перед движением робота.\n"
        "- Безопасность: человек в зоне работы -> немедленная пауза."
    )


def _secretary_plan(goal: str) -> str:
    return (
        "Контур умного секретаря:\n"
        f"Фокус: {goal or 'фильтрация контактов и приоритетов'}\n"
        "- Правила: VIP, рабочие, неизвестные, спам, тихий режим.\n"
        "- Действия: принять сообщение, отложить, напомнить, соединить, создать задачу.\n"
        "- Источники: Telegram/API/локальные уведомления, только после настройки токенов и разрешений.\n"
        "- Приватность: не читать личные данные без явного доступа и журнала действий."
    )


def _wellbeing_plan(goal: str) -> str:
    return (
        "Контур психологической поддержки:\n"
        f"Режим: {goal or 'здоровый рабочий ритм'}\n"
        "- Напоминания: сон, еда, вода, перерывы, важные задачи.\n"
        "- Диалог: короткая поддержка, легкая ирония, без грубости.\n"
        "- Сигналы: настроение из текста/голоса, усталость по частоте ошибок, долгие сессии.\n"
        "- Ограничение: это не медицинская диагностика и не замена специалисту."
    )


def engineering_design_action(parameters: dict | None = None, **kwargs: Any) -> str:
    if not isinstance(parameters, dict):
        parameters = {}
    if kwargs:
        parameters = {**kwargs, **parameters}

    action = str(parameters.get("action", "plan")).strip().lower()
    goal = str(parameters.get("goal") or parameters.get("description") or "").strip()
    constraints = str(parameters.get("constraints", "")).strip()

    log_security_event(
        "engineering_design",
        f"{action}: {goal[:300]}",
        severity="INFO",
        source="engineering_design",
        category="automation",
        metadata={"constraints": constraints[:300], "timestamp": datetime.now().isoformat()},
    )

    if _has_unsafe_design_intent(" ".join([action, goal, constraints])):
        return _safe_boundary()

    if action in {"plan", "design", "cad", "3d"}:
        return _design_plan(goal, constraints)
    if action in {"simulate", "simulation", "test"}:
        return _simulation_plan(goal)
    if action in {"hud", "diagnostics", "diagnostic", "onboard"}:
        return _hud_plan(goal)
    if action in {"workshop", "robotics", "robot", "manufacturing"}:
        return _workshop_plan(goal)
    if action in {"secretary", "contacts", "filter_contacts"}:
        return _secretary_plan(goal)
    if action in {"support", "wellbeing", "dialogue", "persona"}:
        return _wellbeing_plan(goal)
    if action == "status":
        return (
            "Engineering Design Core active: plan/design/CAD, simulation, HUD diagnostics, "
            "robotic workshop planning, smart secretary, and wellbeing dialogue. Weaponization is blocked."
        )
    return "Unknown engineering_design action. Use status, plan, simulate, hud, workshop, secretary, or support."
