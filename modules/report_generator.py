"""Monitoring report generator — DOCX, XLSX, HTML, CSV."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from docx import Document
from docx.shared import Pt

from modules.db import db_session
from modules.models import ReportType
from modules.utils import format_pct, ROOT_DIR, to_iso

EXPORTS_DIR = ROOT_DIR / "data" / "exports"


def _filter_mentions(
    brand_id: int,
    start: Optional[datetime],
    end: Optional[datetime],
) -> list[dict]:
    with db_session() as conn:
        query = "SELECT * FROM mentions WHERE brand_id = ?"
        params: list = [brand_id]
        if start:
            query += " AND published_at >= ?"
            params.append(to_iso(start))
        if end:
            query += " AND published_at <= ?"
            params.append(to_iso(end))
        query += " ORDER BY published_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def _build_summary(mentions: list[dict], brand_name: str) -> str:
    total = len(mentions)
    if total == 0:
        return f"{brand_name} için seçilen dönemde mention bulunamadı."

    sentiments = [m.get("final_sentiment") or m.get("local_sentiment") or "nötr" for m in mentions]
    neg = sum(1 for s in sentiments if s == "negatif")
    pos = sum(1 for s in sentiments if s == "pozitif")
    neu = total - neg - pos

    topics: dict[str, int] = {}
    for m in mentions:
        cat = m.get("topic_category") or "Diğer"
        topics[cat] = topics.get(cat, 0) + 1

    top_neg_topics = sorted(
        [(k, v) for k, v in topics.items() if k not in ("Diğer", "Kampanya / İndirim")],
        key=lambda x: -x[1],
    )[:4]

    neg_pct = format_pct(neg, total)
    lines = [
        f"Toplam {total} mention analiz edilmiştir.",
        f"Negatif içerikler toplam konuşmanın {neg_pct}'sini oluşturmuştur. "
        f"Pozitif oran {format_pct(pos, total)}, nötr oran {format_pct(neu, total)}.",
    ]
    if top_neg_topics:
        parts = [f"%{format_pct(v, total).strip('%')} ile {k}" for k, v in top_neg_topics]
        lines.append(
            "Negatif paylaşımlarda en yoğun temalar: " + ", ".join(parts) + " olmuştur."
        )

    crisis_items = [m for m in mentions if float(m.get("crisis_score") or 0) >= 60]
    if crisis_items:
        lines.append(
            f"{len(crisis_items)} içerik kriz riski taşımaktadır — manual review önerilir."
        )

    excluded = [m for m in mentions if m.get("review_status") == "exclude"]
    if excluded:
        lines.append(
            "Yurt dışı ve alakasız içerikler exclusion filtresiyle ayrıştırılmıştır."
        )

    return " ".join(lines)


def generate_report(
    brand_id: int,
    brand_name: str,
    report_type: ReportType,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> dict:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    mentions = _filter_mentions(brand_id, start, end)
    summary = _build_summary(mentions, brand_name)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = brand_name.replace(" ", "_").lower()
    base = EXPORTS_DIR / f"{safe_name}_{report_type.value}_{ts}"

    # CSV / XLSX via pandas
    df = pd.DataFrame(mentions)
    csv_path = base.with_suffix(".csv")
    xlsx_path = base.with_suffix(".xlsx")
    if not df.empty:
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Mentions", index=False)
            summary_df = pd.DataFrame({"Özet": [summary]})
            summary_df.to_excel(writer, sheet_name="Özet", index=False)
    else:
        pd.DataFrame().to_csv(csv_path, index=False)
        pd.DataFrame({"Özet": [summary]}).to_excel(xlsx_path, index=False)

    # HTML
    html_path = base.with_suffix(".html")
    html_content = _render_html(brand_name, report_type.value, summary, mentions)
    html_path.write_text(html_content, encoding="utf-8")

    # DOCX
    docx_path = base.with_suffix(".docx")
    _write_docx(docx_path, brand_name, report_type.value, summary, mentions)

    with db_session() as conn:
        conn.execute(
            """INSERT INTO reports
               (brand_id, report_period_start, report_period_end, report_type,
                summary_text, export_docx_path, export_xlsx_path, export_html_path)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                brand_id,
                to_iso(start),
                to_iso(end),
                report_type.value,
                summary,
                str(docx_path),
                str(xlsx_path),
                str(html_path),
            ),
        )

    return {
        "summary": summary,
        "mention_count": len(mentions),
        "docx_path": str(docx_path),
        "xlsx_path": str(xlsx_path),
        "html_path": str(html_path),
        "csv_path": str(csv_path),
    }


def _render_html(brand: str, rtype: str, summary: str, mentions: list[dict]) -> str:
    rows = ""
    for m in mentions[:50]:
        content = (m.get("content") or m.get("title") or "")[:150]
        rows += f"""<tr>
            <td>{content}</td>
            <td>{m.get('source_platform','')}</td>
            <td>{m.get('local_sentiment','')}</td>
            <td>{m.get('topic_category','')}</td>
            <td>{m.get('crisis_score',0)}</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html lang="tr">
<head><meta charset="utf-8"><title>{brand} — Monitoring Raporu</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 2rem; }}
h1 {{ color: #2c3e50; }}
.summary {{ background: #f8f9fa; padding: 1rem; border-radius: 8px; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1rem; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background: #34495e; color: white; }}
.neg {{ color: #e74c3c; }}
</style></head>
<body>
<h1>{brand} — {rtype.title()} Monitoring Raporu</h1>
<p>Oluşturulma: {datetime.now().strftime('%d.%m.%Y %H:%M')}</p>
<div class="summary"><h2>Genel Özet</h2><p>{summary}</p></div>
<h2>Örnek İçerikler</h2>
<table>
<tr><th>İçerik</th><th>Kaynak</th><th>Sentiment</th><th>Tema</th><th>Kriz Skoru</th></tr>
{rows}
</table>
<p><em>Doğrulanmamış kullanıcı iddiaları tırnak içinde ve "paylaşımlarda dile getirildi" formatında değerlendirilmelidir.</em></p>
</body></html>"""


def _write_docx(path: Path, brand: str, rtype: str, summary: str, mentions: list[dict]) -> None:
    doc = Document()
    doc.add_heading(f"{brand} — {rtype.title()} Monitoring Raporu", 0)
    doc.add_paragraph(f"Oluşturulma: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    doc.add_heading("Genel Özet", level=1)
    doc.add_paragraph(summary)

    doc.add_heading("Kaynak Dağılımı", level=2)
    sources: dict[str, int] = {}
    for m in mentions:
        s = m.get("source_platform") or "Bilinmiyor"
        sources[s] = sources.get(s, 0) + 1
    for src, cnt in sorted(sources.items(), key=lambda x: -x[1])[:10]:
        doc.add_paragraph(f"{src}: {cnt} mention", style="List Bullet")

    doc.add_heading("Öne Çıkan İçerikler", level=2)
    for m in mentions[:15]:
        content = (m.get("content") or m.get("title") or "")[:200]
        p = doc.add_paragraph()
        p.add_run(f'"{content}"').italic = True
        p.add_run(
            f" — {m.get('source_platform','')} | "
            f"Sentiment: {m.get('local_sentiment','')} | "
            f"Tema: {m.get('topic_category','')}"
        )

    doc.add_heading("Aksiyon Önerileri", level=2)
    doc.add_paragraph(
        "Kriz skoru yüksek içerikler için manual review tamamlanması önerilir. "
        "Exclusion QA sonuçları doğrultusunda filtre ayarları gözden geçirilebilir."
    )
    doc.save(str(path))
