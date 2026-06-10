"""Brand profile CRUD operations."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from modules.db import db_session
from modules.models import BrandKeyword, BrandProfile, KeywordType
from modules.utils import load_yaml, safe_json_dumps, set_setting


def list_brands() -> list[dict]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM brand_profiles ORDER BY display_name"
        ).fetchall()
        return [dict(r) for r in rows]


def get_brand(brand_id: int) -> Optional[dict]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM brand_profiles WHERE id = ?", (brand_id,)
        ).fetchone()
        return dict(row) if row else None


def create_brand(profile: BrandProfile) -> int:
    now = datetime.utcnow().isoformat()
    with db_session() as conn:
        cur = conn.execute(
            """INSERT INTO brand_profiles
               (brand_name, display_name, sector, country_focus, created_at, updated_at, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                profile.brand_name,
                profile.display_name,
                profile.sector,
                profile.country_focus or "Türkiye",
                now,
                now,
                profile.notes,
            ),
        )
        return cur.lastrowid


def update_brand(brand_id: int, profile: BrandProfile) -> None:
    now = datetime.utcnow().isoformat()
    with db_session() as conn:
        conn.execute(
            """UPDATE brand_profiles SET
               brand_name=?, display_name=?, sector=?, country_focus=?, updated_at=?, notes=?
               WHERE id=?""",
            (
                profile.brand_name,
                profile.display_name,
                profile.sector,
                profile.country_focus,
                now,
                profile.notes,
                brand_id,
            ),
        )


def delete_brand(brand_id: int) -> None:
    with db_session() as conn:
        conn.execute("DELETE FROM brand_profiles WHERE id = ?", (brand_id,))


def get_keywords(brand_id: int, keyword_type: Optional[KeywordType] = None) -> list[dict]:
    with db_session() as conn:
        if keyword_type:
            rows = conn.execute(
                """SELECT * FROM brand_keywords
                   WHERE brand_id = ? AND keyword_type = ? AND is_active = 1
                   ORDER BY keyword""",
                (brand_id, keyword_type.value),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM brand_keywords
                   WHERE brand_id = ? AND is_active = 1 ORDER BY keyword_type, keyword""",
                (brand_id,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_keyword_lists(brand_id: int) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {
        "include": [],
        "exclude": [],
        "exception": [],
        "competitor": [],
        "risk": [],
    }
    for kw in get_keywords(brand_id):
        ktype = kw["keyword_type"]
        if ktype in result:
            result[ktype].append(kw["keyword"])
    return result


def set_keywords(brand_id: int, keyword_type: KeywordType, keywords: list[str]) -> None:
    with db_session() as conn:
        conn.execute(
            "DELETE FROM brand_keywords WHERE brand_id = ? AND keyword_type = ?",
            (brand_id, keyword_type.value),
        )
        for kw in keywords:
            kw = kw.strip()
            if not kw:
                continue
            conn.execute(
                """INSERT INTO brand_keywords
                   (brand_id, keyword, keyword_type, weight, is_active)
                   VALUES (?, ?, ?, 1, 1)""",
                (brand_id, kw, keyword_type.value),
            )


def parse_keyword_text(text: str) -> list[str]:
    lines = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            lines.append(line)
    return lines


def get_brand_categories(brand_id: int) -> list[str]:
    key = f"brand_{brand_id}_categories"
    with db_session() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        if row:
            return json.loads(row["value"])
    default = load_yaml("default_categories.yaml")
    return list(default.get("categories", {}).keys()) or ["Diğer"]


def set_brand_categories(brand_id: int, categories: list[str]) -> None:
    set_setting(f"brand_{brand_id}_categories", safe_json_dumps(categories))


def create_from_template(template_key: str = "carrefoursa") -> int:
    templates = load_yaml("default_brand_templates.yaml")
    tpl = templates.get("templates", {}).get(template_key)
    if not tpl:
        raise ValueError(f"Şablon bulunamadı: {template_key}")

    profile = BrandProfile(
        brand_name=tpl["brand_name"],
        display_name=tpl["display_name"],
        sector=tpl.get("sector"),
        country_focus=tpl.get("country_focus", "Türkiye"),
        notes=tpl.get("notes"),
    )
    brand_id = create_brand(profile)

    mapping = {
        KeywordType.INCLUDE: tpl.get("include", []),
        KeywordType.EXCLUDE: tpl.get("exclude", []),
        KeywordType.EXCEPTION: tpl.get("exception", []),
        KeywordType.COMPETITOR: tpl.get("competitor", []),
        KeywordType.RISK: tpl.get("risk", []),
    }
    for ktype, kws in mapping.items():
        set_keywords(brand_id, ktype, kws)

    if tpl.get("categories"):
        set_brand_categories(brand_id, tpl["categories"])

    return brand_id
