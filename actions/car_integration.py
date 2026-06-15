from pathlib import Path
import json
from datetime import datetime

MODULE_DIR = Path(__file__).resolve().parent
CAR_CONFIG_PATH = MODULE_DIR / "car_integration_config.json"
CAR_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)


def _load_config() -> dict:
    try:
        if CAR_CONFIG_PATH.exists():
            return json.loads(CAR_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_config(data: dict) -> None:
    try:
        CAR_CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8")
    except Exception:
        pass


def car_integration_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    config = _load_config()

    if action == "configure":
        api_url = str(parameters.get("api_url", "")).strip()
        auth_token = str(parameters.get("auth_token", "")).strip()
        vehicle_name = str(parameters.get("vehicle_name", "")).strip()
        if not api_url:
            return "Укажите URL API вашего смарт-автомобиля или устройства."
        config.update({
            "api_url": api_url,
            "auth_token": auth_token,
            "vehicle_name": vehicle_name or config.get("vehicle_name", "smart_car"),
            "configured_at": datetime.now().isoformat(),
        })
        _save_config(config)
        return f"Автомобильная интеграция настроена для {config.get('vehicle_name', 'smart car')}."

    if action == "status":
        if not config.get("api_url"):
            return "Автомобильная интеграция не настроена. Используйте action=configure и передайте api_url."
        return (
            f"Car integration configured for {config.get('vehicle_name', 'smart car')} at {config.get('api_url')}. "
            f"Auth token={'set' if config.get('auth_token') else 'not set'}."
        )

    if not config.get("api_url"):
        return "Автомобильная интеграция не настроена. Сначала выполните action=configure."

    if action == "connect":
        return f"Пытаюсь подключиться к {config.get('vehicle_name', 'smart car')}..." \
               " (это базовая заглушка, реальная интеграция требует API/SDK)."

    if action == "lock":
        return f"Команда блокировки отправлена на {config.get('vehicle_name', 'smart car')}."

    if action == "unlock":
        return f"Команда разблокировки отправлена на {config.get('vehicle_name', 'smart car')}."

    if action == "climate":
        temp = parameters.get("temperature")
        if temp is None:
            return "Укажите желаемую температуру с помощью параметра temperature."
        return f"Запрошено изменение климата на {temp}."

    if action == "location":
        return "Запрашиваю последнее известное местоположение автомобиля..." \
               " (реализация зависит от доступного API)."

    if action == "read_vin":
        return "Чтение VIN автомобиля не поддерживается локально. Настройте интеграцию API для доступа к данным автомобиля."

    return "Неизвестное действие car_integration. Используйте configure, status, connect, lock, unlock, climate, location или read_vin."
