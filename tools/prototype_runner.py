"""Простой прототипный раннер, который стартует зрение, слух, оркестратор и проактивный движок
и демонстрирует базовый поток событий.
"""
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path so `actions.*`, `core.*`, `memory.*` imports work
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from actions.vision import VisionMonitor
from core.hearing import SimpleListener
from actions.mqtt_orchestrator import MQTTOrchestrator
from core.proactive import evaluate
from memory.chroma_wrapper import add as mem_add


def vision_cb(evt):
    print('[PROTOTYPE] Vision:', evt)
    # store memory
    if evt.get('event') == 'person':
        mem_add('person_detected', {'source': 'vision'})


def audio_cb(evt):
    print('[PROTOTYPE] Audio:', evt)
    if evt.get('event') == 'speech_start':
        mem_add('user_spoke', {'rms': evt.get('rms')})


def main():
    print('Starting prototype...')
    orch = MQTTOrchestrator()
    orch.connect()

    v = VisionMonitor(callback=vision_cb, interval=1.0)
    v.start()

    a = SimpleListener(callback=audio_cb)
    a.start()

    try:
        # main loop: aggregate state and run proactive engine every 5s
        while True:
            # crude state from memory/placeholder sensors
            state = {'person': False, 'door_open': False}
            # evaluate rules
            actions = evaluate(state)
            if actions:
                print('[PROTOTYPE] Proactive actions:', actions)
            time.sleep(5)
    except KeyboardInterrupt:
        print('Stopping...')
        v.stop()
        a.stop()


if __name__ == '__main__':
    main()
