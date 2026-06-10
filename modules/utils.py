"""Shared utilities for MonitorQA TR."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml
from dateutil import parser as date_parser
from dotenv import load_dotenv

from modules.db import db_session

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"

load_dotenv(ROOT_DIR / ".env")

# UI color constants
COLOR_NEGATIVE = "#E74C3C"
COLOR_POSITIVE = "#27AE60"
COLOR_NEUTRAL = "#7F8C8D"
COLOR_REVIEW = "#E67E22"
COLOR_CRISIS = "#922B21"


def load_yaml(filename: str) -> dict:
    path = CONFIG_DIR / filename
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def parse_datetime(value: Any) -> Optional[datetime]:
    if value is None or (isinstance(value, float) and str(value) == "nan"):
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date_parser.parse(text)
    except (ValueError, TypeError, OverflowError):
        return None


def to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat()


def safe_json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def safe_json_loads(text: Optional[str], default: Any = None) -> Any:
    if not text:
        return default
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return default


def get_setting(key: str, default: str = "") -> str:
    with db_session() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        if row:
            return row["value"]
    env_val = os.getenv(key.upper(), "")
    return env_val or default


def set_setting(key: str, value: str) -> None:
    with db_session() as conn:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def format_pct(value: float, total: float) -> str:
    if total <= 0:
        return "0%"
    return f"{(value / total * 100):.1f}%"


def sentiment_color(sentiment: Optional[str]) -> str:
    if not sentiment:
        return COLOR_NEUTRAL
    s = sentiment.lower()
    if s in ("pozitif", "positive"):
        return COLOR_POSITIVE
    if s in ("negatif", "negative"):
        return COLOR_NEGATIVE
    if s in ("belirsiz", "ambiguous"):
        return COLOR_REVIEW
    return COLOR_NEUTRAL


def risk_badge(risk: str) -> str:
    mapping = {
        "düşük": "🟢 Düşük",
        "orta": "🟠 Orta",
        "yüksek": "🔴 Yüksek",
        "kritik": "⛔ Kritik",
    }
    return mapping.get(risk.lower(), risk)


def normalize_sentiment_label(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = value.strip().lower()
    mapping = {
        "positive": "pozitif",
        "pozitif": "pozitif",
        "negative": "negatif",
        "negatif": "negatif",
        "neutral": "nötr",
        "nötr": "nötr",
        "notr": "nötr",
        "ambiguous": "belirsiz",
        "belirsiz": "belirsiz",
    }
    return mapping.get(v, v)


def truncate_text(text: str, max_len: int = 120) -> str:
    text = text or ""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."
