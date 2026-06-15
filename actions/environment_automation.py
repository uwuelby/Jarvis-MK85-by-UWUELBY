from pathlib import Path
import json
from datetime import datetime
from actions.gadget_control import ORCHESTRATOR

MODULE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = MODULE_DIR / "environment_automation_config.json"
LOG_PATH = MODULE_DIR / "environment_automation_log.jsonl"
CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)

DEFAULT_SCENES = {
    "welcome_home": [
        {"topic": "home/light/command", "payload": "on"},
        {"topic": "home/thermostat/set", "payload": "22"},
    ],
    "good_night": [
        {"topic": "home/light/command", "payload": "off"},
        {"topic": "home/thermostat/set", "payload": "18"},
    ],
}

ALIAS_TOPICS = {
    "light": "home/light/command",
    "lights": "home/light/command",
    "temperature": "home/thermostat/set",
    "thermostat": "home/thermostat/set",
    "climate": "home/thermostat/set",
    "scene": "home/scene/set",
    "door": "home/door/command",
    "lock": "home/door/lock",
}


def _write_log(entry: dict) -> None:
    entry = {**entry, "timestamp": datetime.now().isoformat()}
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _save_config(config: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _publish(topic: str, payload: str) -> str:
    if not topic:
        return "No topic provided."
    ORCHESTRATOR.publish(topic, payload)
    return f"Published {payload} to {topic}."


def _load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {
        "scenes": DEFAULT_SCENES.copy(),
        "triggers": {"arrival_scene": "welcome_home", "departure_scene": "good_night"},
        "devices": {},
        "rules": [],
    }


def _parse_command_text(command_text: str, devices: dict) -> list[dict]:
    commands = []
    if not command_text:
        return commands

    try:
        parsed = json.loads(command_text)
        if isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict) and item.get("payload") is not None:
                    commands.append(item)
            return commands
        if isinstance(parsed, dict) and parsed.get("payload") is not None:
            return [parsed]
    except Exception:
        pass

    for part in command_text.split(","):
        candidate = part.strip()
        if not candidate:
            continue
        if ":" in candidate:
            key, value = [x.strip() for x in candidate.split(":", 1)]
            topic = ALIAS_TOPICS.get(key.lower())
            if not topic and key in devices:
                topic = devices[key].get("command_topic")
                commands.append({"device": key, "payload": value})
            else:
                topic = topic or key
                commands.append({"topic": topic, "payload": value})
        else:
            commands.append({"topic": candidate, "payload": "on"})
    return commands


def _execute_scene(scene_name: str) -> str:
    config = _load_config()
    scenes = config.get("scenes", {})
    devices = config.get("devices", {})
    scene = scenes.get(scene_name)
    if not scene:
        return f"Scene '{scene_name}' not found."
    results = []
    for cmd in scene:
        topic = cmd.get("topic")
        payload = str(cmd.get("payload", "")).strip()
        if not topic and cmd.get("device"):
            device_info = devices.get(cmd["device"])
            if device_info:
                topic = device_info.get("command_topic")
            else:
                results.append(f"Unknown device '{cmd['device']}' in scene '{scene_name}'.")
                continue
        results.append(_publish(topic, payload))
    _write_log({"type": "execute_scene", "scene": scene_name, "results": results})
    return "\n".join(results)


def environment_automation_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    scene = str(parameters.get("scene", "")).strip()
    commands = str(parameters.get("commands", "")).strip()
    topic = str(parameters.get("topic", "")).strip()
    payload = str(parameters.get("payload", "")).strip()
    temperature = str(parameters.get("temperature", "")).strip()
    brightness = str(parameters.get("brightness", "")).strip()
    device = str(parameters.get("device", "")).strip()
    status_topic = str(parameters.get("status_topic", "")).strip()
    device_type = str(parameters.get("type", "")).strip()
    rule_name = str(parameters.get("rule_name", "")).strip()
    event = str(parameters.get("event", "")).strip().lower()
    target = str(parameters.get("target", "")).strip()
    condition = str(parameters.get("condition", "")).strip()

    config = _load_config()
    scenes = config.setdefault("scenes", DEFAULT_SCENES.copy())
    triggers = config.setdefault("triggers", {"arrival_scene": "welcome_home", "departure_scene": "good_night"})
    devices = config.setdefault("devices", {})
    rules = config.setdefault("rules", [])

    if action == "status":
        loaded_scenes = ", ".join(sorted(scenes.keys()))
        arrival = triggers.get("arrival_scene", "welcome_home")
        departure = triggers.get("departure_scene", "good_night")
        registered = ", ".join(sorted(devices.keys())) or "no devices"
        rule_count = len(rules)
        return (
            f"Environment automation active. Scenes: {loaded_scenes}. "
            f"Arrival scene: {arrival}. Departure scene: {departure}. "
            f"Registered devices: {registered}. Rules configured: {rule_count}."
        )

    if action == "execute_scene":
        if not scene:
            return "Provide a scene name to execute."
        return _execute_scene(scene)

    if action == "register_scene":
        if not scene or not commands:
            return "Provide scene name and commands to register."
        scene_commands = _parse_command_text(commands, devices)
        if not scene_commands:
            return "Could not parse scene commands. Use JSON list or comma-separated key:value pairs."
        scenes[scene] = scene_commands
        _save_config(config)
        _write_log({"type": "register_scene", "scene": scene, "commands": scene_commands})
        return f"Scene '{scene}' registered with {len(scene_commands)} command(s)."

    if action == "arrival_event":
        arrival_scene = triggers.get("arrival_scene", "welcome_home")
        return _execute_scene(arrival_scene)

    if action == "departure_event":
        departure_scene = triggers.get("departure_scene", "good_night")
        return _execute_scene(departure_scene)

    if action == "trigger_event":
        if not event:
            return "Provide an event name to trigger."
        matched = [rule for rule in rules if rule.get("event") == event and (not rule.get("target") or rule.get("target") == target)]
        if not matched:
            return f"No automation rules matched event '{event}'."
        outputs = []
        for rule in matched:
            outputs.append(f"Rule '{rule.get('name')}' triggered scene '{rule.get('scene')}'.")
            outputs.append(_execute_scene(rule.get("scene")))
        return "\n".join(outputs)

    if action == "set_arrival_scene":
        if not scene:
            return "Provide arrival scene name."
        triggers["arrival_scene"] = scene
        _save_config(config)
        return f"Arrival scene set to '{scene}'."

    if action == "set_departure_scene":
        if not scene:
            return "Provide departure scene name."
        triggers["departure_scene"] = scene
        _save_config(config)
        return f"Departure scene set to '{scene}'."

    if action == "register_device":
        if not device or not topic:
            return "Provide device name and command topic to register."
        devices[device] = {
            "command_topic": topic,
            "status_topic": status_topic,
            "type": device_type,
        }
        _save_config(config)
        _write_log({"type": "register_device", "device": device, "topic": topic})
        return f"Registered device '{device}' with command topic '{topic}'."

    if action == "list_devices":
        if not devices:
            return "No smart devices registered yet."
        items = [f"{name}: {info.get('command_topic')}" for name, info in devices.items()]
        return "Registered devices:\n" + "\n".join(items)

    if action == "discover_devices":
        ORCHESTRATOR.subscribe("home/+/status")
        return (
            "Started listening for smart device status announcements on MQTT. "
            "Register devices manually with register_device once discovered."
        )

    if action == "device_command":
        if not device or not payload:
            return "Provide device name and payload for the command."
        device_info = devices.get(device)
        if not device_info:
            return f"Device '{device}' is not registered."
        topic_name = device_info.get("command_topic")
        return _publish(topic_name, payload)

    if action == "add_rule":
        if not rule_name or not event or not scene:
            return "Provide rule_name, event, and scene to create an automation rule."
        rules.append({"name": rule_name, "event": event, "target": target, "scene": scene, "condition": condition})
        _save_config(config)
        return f"Added automation rule '{rule_name}' for event '{event}' -> scene '{scene}'."

    if action == "list_rules":
        if not rules:
            return "No automation rules defined."
        items = [f"{rule.get('name')}: event={rule.get('event')} target={rule.get('target')} scene={rule.get('scene')}" for rule in rules]
        return "Configured rules:\n" + "\n".join(items)

    if action == "remove_rule":
        if not rule_name:
            return "Provide rule_name to remove."
        new_rules = [rule for rule in rules if rule.get("name") != rule_name]
        if len(new_rules) == len(rules):
            return f"Rule '{rule_name}' not found."
        config["rules"] = new_rules
        _save_config(config)
        return f"Removed automation rule '{rule_name}'."

    if action == "set_light":
        if not brightness:
            return "Provide brightness or on/off for the light."
        topic_name = ALIAS_TOPICS.get("light")
        return _publish(topic_name, brightness)

    if action == "set_temperature":
        if not temperature:
            return "Provide desired temperature."
        topic_name = ALIAS_TOPICS.get("temperature")
        return _publish(topic_name, temperature)

    if action == "command":
        if topic and payload:
            result = _publish(topic, payload)
            _write_log({"type": "custom_command", "topic": topic, "payload": payload})
            return result
        return "Provide topic and payload for the command."

    return (
        "Unknown environment_automation action. Use status, execute_scene, register_scene, arrival_event, "
        "departure_event, trigger_event, set_arrival_scene, set_departure_scene, register_device, "
        "list_devices, discover_devices, device_command, add_rule, list_rules, remove_rule, "
        "set_light, set_temperature, command."
    )
