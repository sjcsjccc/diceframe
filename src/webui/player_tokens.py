"""Independent per-player access tokens for self-service solo play."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import web


logger = logging.getLogger("trpg")

MAX_PLAYER_TOKENS = 128
MAX_LABEL_CHARS = 40
LAST_SEEN_FLUSH_SECONDS = 60
PLAYER_TOKEN_PREFIX = "dfp_"


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _digest(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def sanitize_label(value: object) -> str:
    return " ".join(str(value or "").split())[:MAX_LABEL_CHARS]


class PlayerTokenStore:
    """Per-player credentials stored as SHA-256 digests."""

    def __init__(self, data_dir: Path, max_tokens: int = MAX_PLAYER_TOKENS) -> None:
        self.path = Path(data_dir) / "player_tokens.json"
        self.max_tokens = max(1, int(max_tokens))
        self._tokens: list[dict] = self._load()
        self._last_flush = 0.0

    def entries(self) -> list[dict]:
        """Public metadata list for owner management UI."""
        return [
            {
                "id": entry["id"],
                "label": entry["label"],
                "created_at": entry["created_at"],
                "last_seen_at": entry["last_seen_at"],
            }
            for entry in sorted(
                self._tokens,
                key=lambda item: item["created_at"],
                reverse=True,
            )
        ]

    def verify(self, token: str) -> dict | None:
        """Verify a Bearer token against active player tokens."""
        candidate = str(token or "").strip()
        if not candidate:
            return None
        digest = _digest(candidate)
        for entry in self._tokens:
            if secrets.compare_digest(entry["digest"], digest):
                self._touch(entry)
                return entry
        return None

    def has(self, token_id: str) -> bool:
        target = str(token_id or "")
        return bool(target) and any(entry["id"] == target for entry in self._tokens)

    def issue(self, label: str = "") -> tuple[str, dict]:
        raw_token = f"{PLAYER_TOKEN_PREFIX}{secrets.token_urlsafe(24)}"
        entry = {
            "id": secrets.token_hex(8),
            "label": sanitize_label(label),
            "digest": _digest(raw_token),
            "created_at": _now_iso(),
            "last_seen_at": "",
        }
        self._tokens.append(entry)
        while len(self._tokens) > self.max_tokens:
            self._tokens.remove(
                min(
                    self._tokens,
                    key=lambda item: item["last_seen_at"] or item["created_at"],
                )
            )
        self._save()
        return raw_token, {
            "id": entry["id"],
            "label": entry["label"],
            "created_at": entry["created_at"],
            "last_seen_at": entry["last_seen_at"],
        }

    def revoke(self, token_id: str) -> bool:
        target = str(token_id or "").strip()
        remaining = [entry for entry in self._tokens if entry["id"] != target]
        if len(remaining) == len(self._tokens):
            return False
        self._tokens = remaining
        self._save()
        return True

    def revoke_all(self) -> int:
        count = len(self._tokens)
        self._tokens = []
        self._save()
        return count

    def _touch(self, entry: dict) -> None:
        entry["last_seen_at"] = _now_iso()
        now = time.monotonic()
        if now - self._last_flush < LAST_SEEN_FLUSH_SECONDS:
            return
        self._last_flush = now
        self._save()

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        try:
            with self.path.open(encoding="utf-8") as file:
                payload = json.load(file)
            raw = payload.get("tokens", []) if isinstance(payload, dict) else []
            if not isinstance(raw, list):
                raise ValueError("tokens is not a list")
        except (OSError, ValueError, json.JSONDecodeError, KeyError):
            logger.warning("玩家口令清单损坏，按空清单继续", exc_info=True)
            return []
        entries: list[dict] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            digest = str(item.get("digest") or "")
            if len(digest) != 64:
                continue
            entries.append(
                {
                    "id": str(item.get("id") or secrets.token_hex(8)),
                    "label": sanitize_label(item.get("label")),
                    "digest": digest,
                    "created_at": str(item.get("created_at") or ""),
                    "last_seen_at": str(item.get("last_seen_at") or ""),
                }
            )
        return entries[-self.max_tokens:]

    def _save(self) -> None:
        payload = json.dumps({"tokens": self._tokens}, ensure_ascii=False, indent=2)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(payload, encoding="utf-8")
            temporary.replace(self.path)
        except OSError:
            logger.exception("玩家口令清单写入失败")


PLAYER_TOKENS_KEY = web.AppKey("player_tokens", PlayerTokenStore)
