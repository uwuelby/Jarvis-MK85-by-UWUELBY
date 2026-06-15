from actions.mqtt_orchestrator import MQTTOrchestrator

ORCHESTRATOR = MQTTOrchestrator()
ORCHESTRATOR.connect()


def gadget_control_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    topic = str(parameters.get("topic", "")).strip()
    payload = str(parameters.get("payload", "")).strip()
    device = str(parameters.get("device", "")).strip()
    broker = str(parameters.get("broker", "localhost")).strip()
    port = int(parameters.get("port", 1883))

    if action == "status":
        if ORCHESTRATOR.connected:
            return "Gadget control is connected to MQTT broker and ready to send commands."
        return "Gadget control is initialized but not connected to MQTT broker."

    if action == "connect":
        if broker != ORCHESTRATOR.broker or port != ORCHESTRATOR.port:
            ORCHESTRATOR.broker = broker
            ORCHESTRATOR.port = port
        ORCHESTRATOR.connect()
        return f"Attempting connection to gadget broker {broker}:{port}."

    if action == "publish":
        if not topic:
            return "Provide a topic to publish to."
        ORCHESTRATOR.publish(topic, payload)
        return f"Published payload to topic {topic}."

    if action == "subscribe":
        if not topic:
            return "Provide a topic to subscribe to."
        ORCHESTRATOR.subscribe(topic)
        return f"Subscribed to topic {topic}. Incoming messages will be logged."

    if action == "command":
        if not device or not payload:
            return "Provide both device and payload for a direct command."
        topic_name = f"devices/{device}/command"
        ORCHESTRATOR.publish(topic_name, payload)
        return f"Sent direct command to {device}."

    return "Unknown gadget control action. Use status, connect, publish, subscribe, or command."
