"""Sentiment QA — Talkwalker vs local karşılaştırma."""

import streamlit as st
import pandas as pd

from modules.csv_importer import get_mentions
from modules.db import db_session
from modules.page_helpers import render_brand_selector
from modules.sentiment_engine import analyze_sentiment, compare_sentiments

st.set_page_config(page_title="Sentiment QA — MonitorQA TR", layout="wide")
st.title("Sentiment QA")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

mentions = get_mentions(brand_id=brand_id)
if not mentions:
    st.info("Mention bulunamadı.")
    st.stop()

filter_mode = st.radio("Filtre", ["Tümü", "Çelişki", "Düşük confidence", "Manual review önerisi"])

rows = []
for m in mentions:
    text = " ".join(filter(None, [m.get("title"), m.get("content")]))
    local = analyze_sentiment(text)
    cmp = compare_sentiments(m.get("talkwalker_sentiment"), local)
    row = {
        "id": m["id"],
        "İçerik": (text or "")[:100],
        "Talkwalker": cmp["talkwalker_sentiment"] or "—",
        "Local": cmp["local_sentiment"],
        "Final": cmp["final_sentiment"] or "—",
        "Confidence": f"{cmp['confidence']:.2f}",
        "Gerekçe": cmp["reason"][:80],
        "Manual review": "Evet" if cmp["needs_manual_review"] else "Hayır",
        "Çelişki": cmp["conflict"],
    }
    if filter_mode == "Çelişki" and not cmp["conflict"]:
        continue
    if filter_mode == "Düşük confidence" and cmp["confidence"] >= 0.6:
        continue
    if filter_mode == "Manual review önerisi" and not cmp["needs_manual_review"]:
        continue
    rows.append(row)

st.dataframe(pd.DataFrame(rows), use_container_width=True, height=400)

st.subheader("Manuel Override")
mention_ids = [r["id"] for r in rows]
if mention_ids:
    sel_id = st.selectbox("Mention ID", mention_ids)
    new_sentiment = st.selectbox("Yeni sentiment", ["pozitif", "negatif", "nötr", "belirsiz"])
    if st.button("Sentiment güncelle"):
        with db_session() as conn:
            conn.execute(
                "UPDATE mentions SET final_sentiment = ?, review_status = 'reviewed' WHERE id = ?",
                (new_sentiment, sel_id),
            )
        st.success("Güncellendi")
        st.rerun()
