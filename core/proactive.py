"""Простой проактивный движок: правила читаются из config/proactive_rules.json
и применяются к текущему состоянию сенсоров.
"""
from pathlib import Path
import json

RULES_PATH = Path(__file__).resolve().parent.parent / 'config' / 'proactive_rules.json'


def load_rules():
    try:
        if RULES_PATH.exists():
            return json.loads(RULES_PATH.read_text(encoding='utf-8'))
    except Exception:
        pass
    # default simple rules
    return [
        {
            'id': 'alert_open_door_noone',
            'when': {'person': False, 'door_open': True},
            'action': {'type': 'alert', 'message': 'Door is open and no one detected.'}
        }
    ]


def evaluate(state: dict):
    """Evaluate rules against `state` (dict) and return list of actions to perform."""
    actions = []
    rules = load_rules()
    for r in rules:
        cond = r.get('when', {})
        match = True
        for k, v in cond.items():
            if state.get(k) != v:
                match = False
                break
        if match:
            actions.append(r.get('action'))
    return actions
