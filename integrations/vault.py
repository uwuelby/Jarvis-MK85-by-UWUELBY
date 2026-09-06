from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Iterable

try:
    import hvac
except Exception:  # pragma: no cover - soft dependency
    hvac = None


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _local_vault_path() -> Path:
    return _repo_root() / ".vault_secrets.json"


class SecureConfigLoader:
    """Load secrets from Vault when available, with a JSON fallback for local development.

    Supported environment variables:
      - VAULT_ADDR / VAULT_URL
      - VAULT_TOKEN
      - VAULT_SECRET_PATH
      - VAULT_MOUNT_POINT
    """

    def __init__(
        self,
        url: str | None = None,
        token: str | None = None,
        secret_path: str | None = None,
        mount_point: str | None = None,
        **kwargs: Any,
    ) -> None:
        self.url = url or os.environ.get("VAULT_ADDR") or os.environ.get("VAULT_URL") or "http://127.0.0.1:8200"
        self.token = token or os.environ.get("VAULT_TOKEN")
        self.secret_path = secret_path or os.environ.get("VAULT_SECRET_PATH") or "jarvis"
        self.mount_point = mount_point or os.environ.get("VAULT_MOUNT_POINT") or "secret"
        self.kwargs = kwargs

    def _read_local_fallback(self, keys: Iterable[str]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        path = _local_vault_path()
        if not path.exists():
            return result
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                return result
            for key in keys:
                val = payload.get(key)
                if val is not None:
                    result[key] = val
        except Exception:
            pass
        return result

    def _read_vault(self, keys: Iterable[str]) -> dict[str, Any]:
        if hvac is None:
            return {}

        if not self.token:
            return {}

        result: dict[str, Any] = {}
        try:
            client = hvac.Client(url=self.url, token=self.token, **self.kwargs)
            if not client.is_authenticated():
                return result

            # Try the configured path first, then common secret paths.
            candidates: list[str] = []
            if self.secret_path:
                candidates.append(self.secret_path)
            candidates.extend([
                "jarvis",
                "secret/data/jarvis",
                f"{self.mount_point}/data/{self.secret_path.lstrip('/')}" if self.secret_path else "",
            ])
            seen: set[str] = set()
            for candidate in candidates:
                if not candidate or candidate in seen:
                    continue
                seen.add(candidate)
                try:
                    if candidate.startswith("http://") or candidate.startswith("https://"):
                        continue
                    if candidate.startswith("secret/") or candidate.startswith("kv/"):
                        read = client.secrets.kv.v2.read_secret_version(path=candidate.split("/data/", 1)[-1], mount_point=self.mount_point)
                    else:
                        read = client.secrets.kv.v2.read_secret_version(path=candidate, mount_point=self.mount_point)
                    data = read.get("data", {}).get("data", {}) if isinstance(read, dict) else {}
                    for key in keys:
                        if key in data and data[key] is not None:
                            result[key] = data[key]
                    if result:
                        return result
                except Exception:
                    continue
        except Exception:
            pass
        return result

    def load(self, keys: Iterable[str]) -> dict[str, Any]:
        requested = list(keys)
        combined: dict[str, Any] = {}

        # Prefer Vault if available, but do not fail hard if the service is absent.
        vault_values = self._read_vault(requested)
        for key in requested:
            if key in vault_values and vault_values[key] is not None:
                combined[key] = vault_values[key]

        fallback_values = self._read_local_fallback(requested)
        for key in requested:
            if key not in combined and key in fallback_values and fallback_values[key] is not None:
                combined[key] = fallback_values[key]

        return combined


__all__ = ["SecureConfigLoader"]
