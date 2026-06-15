"""Лёгкая обёртка для векторной памяти.
Если chromadb не установлен — используется файловая JSON-реализация в `memory/vec_mem.json`.
"""
from pathlib import Path
import json
import time
try:
    import chromadb
    CHROMA = True
except Exception:
    CHROMA = False

_MEM_PATH = Path(__file__).resolve().parent / 'vec_mem.json'


def add(text: str, meta: dict = None):
    entry = {
        'text': text,
        'meta': meta or {},
        'ts': int(time.time())
    }
    if CHROMA:
        # placeholder: user should replace with chroma client usage
        print('[MEM] chroma available — implement real insertion', flush=True)
        return

    data = []
    try:
        if _MEM_PATH.exists():
            data = json.loads(_MEM_PATH.read_text(encoding='utf-8') or '[]')
    except Exception:
        data = []
    data.append(entry)
    try:
        _MEM_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as e:
        print(f"[MEM] write failed: {e}", flush=True)


def query_recent(limit: int = 10):
    try:
        if _MEM_PATH.exists():
            data = json.loads(_MEM_PATH.read_text(encoding='utf-8') or '[]')
            return data[-limit:]
    except Exception:
        pass
    return []
