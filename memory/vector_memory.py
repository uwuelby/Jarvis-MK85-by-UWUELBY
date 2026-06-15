import os
import json
import threading
from pathlib import Path

try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
except Exception:
    SentenceTransformer = None
    np = None

try:
    import faiss
except Exception:
    faiss = None

STORAGE = Path("memory/vector_store")
STORAGE.mkdir(parents=True, exist_ok=True)
META_FILE = STORAGE / "meta.jsonl"
INDEX_FILE = STORAGE / "index.faiss"

_lock = threading.Lock()


class VectorMemory:
    def __init__(self, model_name="all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.emb_model = SentenceTransformer(model_name) if SentenceTransformer else None
        self.ids = []
        self.meta = []
        self.dim = 384
        self.index = None
        self._load()

    def _load(self):
        if META_FILE.exists():
            with META_FILE.open("r", encoding="utf-8") as f:
                for line in f:
                    self.meta.append(json.loads(line))
                    self.ids.append(self.meta[-1]["id"])
        if faiss and INDEX_FILE.exists():
            self.index = faiss.read_index(str(INDEX_FILE))
            self.dim = self.index.d
        elif self.emb_model:
            self.dim = self.emb_model.get_sentence_embedding_dimension()

    def _save_meta(self, entry):
        with META_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def add(self, text, meta=None):
        with _lock:
            idx = len(self.ids)
            entry = {"id": idx, "text": text, "meta": meta}
            self._save_meta(entry)
            self.ids.append(idx)
            self.meta.append(entry)
            if self.emb_model and faiss:
                emb = self.emb_model.encode([text], convert_to_numpy=True)
                if self.index is None:
                    self.index = faiss.IndexFlatIP(emb.shape[1])
                self.index.add(emb)
                faiss.write_index(self.index, str(INDEX_FILE))

    def query(self, text, k=5):
        if not self.emb_model:
            # fallback: naive substring search
            results = [m for m in self.meta if text.lower() in m["text"].lower()]
            return results[:k]
        emb = self.emb_model.encode([text], convert_to_numpy=True)
        if self.index is None:
            return []
        D, I = self.index.search(emb, k)
        out = []
        for i in I[0]:
            if i < len(self.meta):
                out.append(self.meta[i])
        return out


# convenience singleton
vmem = VectorMemory() if SentenceTransformer else None
