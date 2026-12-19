from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class SessionRecord:
    session_id: str
    df: pd.DataFrame
    filename: str
    created_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    confirmed_schema: dict[str, str] = field(default_factory=dict)
    free_text_columns: list[str] = field(default_factory=list)


class InMemorySessionStore:
    def __init__(self, ttl_seconds: int = 1800) -> None:
        self.ttl_seconds = ttl_seconds
        self._sessions: dict[str, SessionRecord] = {}

    def _purge_expired(self) -> None:
        now = time.time()
        expired = [k for k, v in self._sessions.items() if now - v.last_seen > self.ttl_seconds]
        for k in expired:
            del self._sessions[k]

    def create(self, df: pd.DataFrame, filename: str, free_text_columns: list[str] | None = None) -> SessionRecord:
        self._purge_expired()
        sid = str(uuid.uuid4())
        rec = SessionRecord(session_id=sid, df=df, filename=filename, free_text_columns=free_text_columns or [])
        self._sessions[sid] = rec
        return rec

    def get(self, session_id: str) -> SessionRecord | None:
        self._purge_expired()
        rec = self._sessions.get(session_id)
        if rec:
            rec.last_seen = time.time()
        return rec

    def set_schema(self, session_id: str, schema: dict[str, str]) -> bool:
        rec = self.get(session_id)
        if not rec:
            return False
        rec.confirmed_schema = dict(schema)
        return True
