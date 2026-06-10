"""Boolean query builder for Talkwalker and other platforms."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from modules.models import QueryPlatform

NEGATIVE_EXCLUDE_WORDS = {
    "bitik", "kötü", "şikayet", "rezalet", "berbat", "mağdur", "pahalı", "dolandırıcılık"
}
CITY_EXCLUDE_WORDS = {
    "paris", "roma", "rome", "istanbul", "ankara", "izmir", "france", "fransa", "spain", "ispanya"
}
GENERIC_BRAND_WORDS = {"carrefour", "market", "store", "shop"}


@dataclass
class QueryRiskWarning:
    level: str  # düşük, orta, yüksek
    message: str


@dataclass
class BuiltQuery:
    query: str
    platform: QueryPlatform
    clause_count: int
    warnings: list[QueryRiskWarning] = field(default_factory=list)
    split_queries: list[str] = field(default_factory=list)


def _format_term(term: str) -> str:
    term = term.strip()
    if not term:
        return ""
    if term.endswith("*"):
        base = term[:-1].strip()
        if " " in base:
            return f'"{base}"*'
        return f"{base}*"
    if " " in term or any(c in term for c in 'çğıöşüÇĞİÖŞÜ'):
        return f'"{term}"'
    return term


def _build_include_clause(include: list[str]) -> str:
    terms = [_format_term(t) for t in include if t.strip()]
    terms = [t for t in terms if t]
    if not terms:
        return ""
    if len(terms) == 1:
        return terms[0]
    return "(" + " OR ".join(terms) + ")"


def _build_exclude_block(exclude: list[str], exceptions: list[str]) -> str:
    excl_terms = [_format_term(t) for t in exclude if t.strip()]
    excl_terms = [t for t in excl_terms if t]
    if not excl_terms:
        return ""

    exc_terms = [_format_term(t) for t in exceptions if t.strip()]
    exc_terms = [t for t in exc_terms if t]

    exclude_or = " OR ".join(excl_terms)
    if exc_terms:
        exc_or = " OR ".join(exc_terms)
        return f"AND NOT (\n{exclude_or}\nAND NOT (\n{exc_or}\n)\n)"
    return f"AND NOT (\n{exclude_or}\n)"


def count_clauses(query: str) -> int:
    """Approximate clause count for Talkwalker Alerts limits."""
    parts = re.split(r"\bOR\b|\bAND\b", query, flags=re.IGNORECASE)
    return len([p for p in parts if p.strip()])


def analyze_query_risks(
    include: list[str],
    exclude: list[str],
    exceptions: list[str],
) -> list[QueryRiskWarning]:
    warnings: list[QueryRiskWarning] = []

    for ex in exclude:
        ex_lower = ex.lower().rstrip("*")
        if ex_lower in NEGATIVE_EXCLUDE_WORDS:
            warnings.append(
                QueryRiskWarning(
                    "yüksek",
                    f"'{ex}' exclude listesinde — negatif müşteri yorumları yanlışlıkla dışlanabilir.",
                )
            )
        if ex_lower in CITY_EXCLUDE_WORDS:
            warnings.append(
                QueryRiskWarning(
                    "orta",
                    f"'{ex}' tek başına exclude — Türkiye bağlamlı içerikler etkilenebilir.",
                )
            )

    if not exceptions:
        warnings.append(
            QueryRiskWarning(
                "yüksek",
                "Exception keyword listesi boş — exclude filtresi fazla agresif olabilir.",
            )
        )

    if include and all(i.lower().rstrip("*") in GENERIC_BRAND_WORDS for i in include):
        warnings.append(
            QueryRiskWarning(
                "orta",
                "Include listesinde yalnızca genel marka adları var — varyasyon eklemeyi düşünün.",
            )
        )

    if len(exclude) > len(include) * 2 and len(exclude) > 5:
        warnings.append(
            QueryRiskWarning(
                "orta",
                "Exclude listesi include'dan çok daha uzun — filtre fazla agresif olabilir.",
            )
        )

    for ex in exclude:
        if "*" in ex and not ex.endswith("*"):
            warnings.append(
                QueryRiskWarning(
                    "orta",
                    f"'{ex}' — wildcard yalnızca kelime sonunda kullanılmalı.",
                )
            )

    return warnings


def split_query_if_needed(query: str, max_clauses: int = 15) -> list[str]:
    clauses = count_clauses(query)
    if clauses <= max_clauses:
        return [query]

    # Simple split: divide OR groups in include
    lines = query.split("\n")
    mid = max(1, len(lines) // 2)
    part1 = "\n".join(lines[:mid])
    part2 = "\n".join(lines[mid:])
    if part1.strip() and part2.strip():
        return [part1.strip(), part2.strip()]
    return [query]


def build_query(
    include: list[str],
    exclude: list[str],
    exceptions: list[str],
    platform: QueryPlatform = QueryPlatform.TALKWALKER_FULL,
    competitors: Optional[list[str]] = None,
    max_alert_clauses: int = 15,
) -> BuiltQuery:
    include_clause = _build_include_clause(include)
    exclude_block = _build_exclude_block(exclude, exceptions)

    if platform == QueryPlatform.GOOGLE_ALERTS:
        terms = " OR ".join(f'"{t}"' if " " in t else t for t in include if t.strip())
        query = terms or ""
        if exclude:
            query += " " + " ".join(f'-"{e}"' if " " in e else f"-{e}" for e in exclude)
    elif platform == QueryPlatform.GENERIC:
        parts = [include_clause]
        if exclude_block:
            parts.append(exclude_block.replace("AND NOT", "NOT"))
        query = "\n".join(p for p in parts if p).strip()
    else:
        parts = [include_clause]
        if exclude_block:
            parts.append(exclude_block)
        query = "\n".join(p for p in parts if p).strip()

    warnings = analyze_query_risks(include, exclude, exceptions)
    clause_count = count_clauses(query)
    split_queries: list[str] = []

    if platform == QueryPlatform.TALKWALKER_ALERTS and clause_count > max_alert_clauses:
        split_queries = split_query_if_needed(query, max_alert_clauses)
        warnings.append(
            QueryRiskWarning(
                "orta",
                f"Talkwalker Alerts clause limiti ({max_alert_clauses}) aşıldı — "
                f"{len(split_queries)} parçaya bölme önerildi.",
            )
        )

    # Parenthesis check
    if query.count("(") != query.count(")"):
        warnings.append(QueryRiskWarning("yüksek", "Parantez sayısı eşleşmiyor."))

    return BuiltQuery(
        query=query,
        platform=platform,
        clause_count=clause_count,
        warnings=warnings,
        split_queries=split_queries,
    )
