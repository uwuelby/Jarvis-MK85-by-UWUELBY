"""Простой MQTT-оркестратор для связи с умными устройствами.
Зависит от `paho.mqtt.client`. Если не установлен — функции логируют вызовы.
"""
try:
    import paho.mqtt.client as mqtt
except Exception:
    mqtt = None

import threading
import time


class MQTTOrchestrator:
    def __init__(self, broker='localhost', port=1883, client_id='jarvis-orchestrator'):
        self.broker = broker
        self.port = port
        self.client_id = client_id
        self.client = None
        self.connected = False

        if mqtt:
            self.client = mqtt.Client(client_id=self.client_id)
            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, rc):
        self.connected = True
        print("[ORCH] MQTT connected", flush=True)

    def _on_message(self, client, userdata, msg):
        print(f"[ORCH] MQTT msg {msg.topic}: {msg.payload}", flush=True)

    def connect(self):
        if mqtt is None:
            print("[ORCH] paho-mqtt not installed — MQTT disabled", flush=True)
            return
        try:
            self.client.connect(self.broker, self.port, 60)
            thread = threading.Thread(target=self.client.loop_forever, daemon=True)
            thread.start()
        except Exception as e:
            print(f"[ORCH] MQTT connect failed: {e}", flush=True)

    def publish(self, topic, payload):
        if self.client:
            try:
                self.client.publish(topic, payload)
            except Exception as e:
                print(f"[ORCH] MQTT publish failed: {e}", flush=True)
        else:
            print(f"[ORCH] MQTT publish (noop): {topic} -> {payload}", flush=True)

    def subscribe(self, topic):
        if self.client:
            try:
                self.client.subscribe(topic)
            except Exception as e:
                print(f"[ORCH] MQTT subscribe failed: {e}", flush=True)
        else:
            print(f"[ORCH] MQTT subscribe (noop): {topic}", flush=True)
