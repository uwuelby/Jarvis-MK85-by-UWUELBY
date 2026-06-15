"""Реальный прогноз погоды через Open-Meteo (бесплатно, без API-ключа).

Geocoding:  https://geocoding-api.open-meteo.com/v1/search
Forecast:   https://api.open-meteo.com/v1/forecast
"""

import requests

# В средах с корпоративным прокси/антивирусом HTTPS перехватывается их корневым
# сертификатом, которого нет в bundle certifi. truststore заставляет ssl
# использовать доверенные сертификаты ОС (Windows), не отключая проверку.
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HTTP_TIMEOUT = 10

# WMO weather interpretation codes -> русское описание
_WEATHER_CODES = {
    0: "ясно",
    1: "преимущественно ясно",
    2: "переменная облачность",
    3: "пасмурно",
    45: "туман",
    48: "изморозь",
    51: "слабая морось",
    53: "морось",
    55: "сильная морось",
    56: "ледяная морось",
    57: "сильная ледяная морось",
    61: "небольшой дождь",
    63: "дождь",
    65: "сильный дождь",
    66: "ледяной дождь",
    67: "сильный ледяной дождь",
    71: "небольшой снег",
    73: "снег",
    75: "сильный снег",
    77: "снежная крупа",
    80: "ливень",
    81: "сильный ливень",
    82: "очень сильный ливень",
    85: "снежный ливень",
    86: "сильный снежный ливень",
    95: "гроза",
    96: "гроза с градом",
    99: "сильная гроза с градом",
}

_TODAY_WORDS = {"", "today", "now", "сегодня", "сейчас", "bugun", "hozir"}
_TOMORROW_WORDS = {"tomorrow", "завтра", "ertaga"}


def _describe(code) -> str:
    try:
        return _WEATHER_CODES.get(int(code), "неизвестно")
    except Exception:
        return "неизвестно"


def _geocode(city: str) -> dict | None:
    params = {"name": city, "count": 1, "language": "ru", "format": "json"}
    resp = requests.get(GEOCODE_URL, params=params, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    results = (resp.json() or {}).get("results") or []
    return results[0] if results else None


def _fetch_forecast(lat: float, lon: float) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": 2,
    }
    resp = requests.get(FORECAST_URL, params=params, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    return resp.json() or {}


def _format_current(place: str, data: dict) -> str:
    cur = data.get("current", {})
    units = data.get("current_units", {})
    temp = cur.get("temperature_2m")
    feels = cur.get("apparent_temperature")
    hum = cur.get("relative_humidity_2m")
    wind = cur.get("wind_speed_10m")
    desc = _describe(cur.get("weather_code"))
    t_unit = units.get("temperature_2m", "°C")
    w_unit = units.get("wind_speed_10m", "км/ч")
    return (
        f"Погода в {place} сейчас: {desc}, {temp}{t_unit} "
        f"(ощущается как {feels}{t_unit}), влажность {hum}%, ветер {wind} {w_unit}."
    )


def _format_daily(place: str, data: dict, day_index: int, label: str) -> str:
    daily = data.get("daily", {})
    units = data.get("daily_units", {})
    try:
        desc = _describe(daily["weather_code"][day_index])
        tmax = daily["temperature_2m_max"][day_index]
        tmin = daily["temperature_2m_min"][day_index]
        precip = daily.get("precipitation_probability_max", [None] * (day_index + 1))[day_index]
        t_unit = units.get("temperature_2m_max", "°C")
    except (KeyError, IndexError, TypeError):
        return _format_current(place, data)
    precip_text = f", вероятность осадков {precip}%" if precip is not None else ""
    return (
        f"Погода в {place} ({label}): {desc}, "
        f"от {tmin}{t_unit} до {tmax}{t_unit}{precip_text}."
    )


def weather_action(
    parameters: dict,
    player=None,
    session_memory=None,
) -> str:
    city = parameters.get("city")
    when = parameters.get("time", "today")

    if not city or not isinstance(city, str) or not city.strip():
        msg = "Для прогноза погоды нужен город."
        _log(msg, player)
        return msg

    city = city.strip()
    when = (when or "today").strip().lower()

    try:
        location = _geocode(city)
        if not location:
            msg = f"Не удалось найти город «{city}»."
            _log(msg, player)
            return msg

        place_parts = [location.get("name", city)]
        if location.get("country"):
            place_parts.append(location["country"])
        place = ", ".join(place_parts)

        data = _fetch_forecast(location["latitude"], location["longitude"])

        if when in _TOMORROW_WORDS:
            msg = _format_daily(place, data, 1, "завтра")
        elif when in _TODAY_WORDS:
            msg = _format_current(place, data)
        else:
            msg = _format_current(place, data)
    except requests.exceptions.RequestException as e:
        msg = f"Не удалось получить погоду для {city}: ошибка сети ({e})."
        _log(msg, player)
        return msg
    except Exception as e:
        msg = f"Не удалось получить погоду для {city}: {e}."
        _log(msg, player)
        return msg

    _log(msg, player)

    if session_memory:
        try:
            session_memory.set_last_search(query=f"weather in {city} {when}", response=msg)
        except Exception:
            pass

    return msg


def _log(message: str, player=None) -> None:
    print(f"[Weather] {message}")
    if player:
        try:
            player.write_log(f"JARVIS: {message}")
        except Exception:
            pass
