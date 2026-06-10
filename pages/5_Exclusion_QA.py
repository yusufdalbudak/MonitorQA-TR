"""Exclusion QA simülasyonu."""

import streamlit as st
import pandas as pd

from modules.brand_profiles import get_keyword_lists
from modules.csv_importer import get_batches, get_mentions
from modules.db import db_session
from modules.exclusion_engine import run_exclusion_simulation
from modules.page_helpers import render_brand_selector

st.set_page_config(page_title="Exclusion QA — MonitorQA TR", layout="wide")
st.title("Exclusion QA")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

batches = get_batches(brand_id)
batch_options = {f"Batch #{b['id']} — {b['file_name'] or b['source_name']} ({b['row_count']})": b["id"] for b in batches}
batch_options["Tüm mentionlar"] = None

selected_batch = st.selectbox("Veri seti", list(batch_options.keys()))
batch_id = batch_options[selected_batch]

mentions = get_mentions(brand_id=brand_id, batch_id=batch_id)
if not mentions:
    st.info("Mention bulunamadı. Önce CSV import yapın.")
    st.stop()

keywords = get_keyword_lists(brand_id)
use_profile = st.checkbox("Profil exclude/exception listelerini kullan", value=True)

if use_profile:
    exclude_kws = keywords["exclude"]
    exception_kws = keywords["exception"]
else:
    exclude_kws = [l.strip() for l in st.text_area("Exclude keywords").splitlines() if l.strip()]
    exception_kws = [l.strip() for l in st.text_area("Exception keywords").splitlines() if l.strip()]

if st.button("Simülasyon çalıştır", type="primary"):
    results = run_exclusion_simulation(
        mentions, exclude_kws, exception_kws, keywords["include"]
    )
    df = pd.DataFrame(results)

    display_cols = [
        "content", "source_platform", "published_at",
        "matched_exclude_keywords", "matched_exception_keywords",
        "local_sentiment", "relevance_score", "exclusion_risk",
        "recommended_action", "exclusion_explanation",
    ]
    available = [c for c in display_cols if c in df.columns]
    st.dataframe(
        df[available].rename(columns={
            "content": "İçerik",
            "source_platform": "Kaynak",
            "published_at": "Tarih",
            "matched_exclude_keywords": "Exclude eşleşme",
            "matched_exception_keywords": "Exception eşleşme",
            "local_sentiment": "Local sentiment",
            "relevance_score": "Relevance",
            "exclusion_risk": "Exclusion risk",
            "recommended_action": "Önerilen aksiyon",
            "exclusion_explanation": "Açıklama",
        }),
        use_container_width=True,
        height=500,
    )

    high = sum(1 for r in results if r.get("exclusion_risk") == "yüksek")
    medium = sum(1 for r in results if r.get("exclusion_risk") == "orta")
    low = sum(1 for r in results if r.get("exclusion_risk") == "düşük")
    excluded = sum(1 for r in results if r.get("exclusion_candidate"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam", len(results))
    c2.metric("Exclude aday", excluded)
    c3.metric("Yüksek risk", high)
    c4.metric("Orta risk", medium)

    if st.button("Test sonucunu kaydet"):
        with db_session() as conn:
            conn.execute(
                """INSERT INTO exclusion_tests
                   (brand_id, total_mentions, excluded_count,
                    high_risk_excluded_count, medium_risk_excluded_count, low_risk_excluded_count)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (brand_id, len(results), excluded, high, medium, low),
            )
        st.success("Exclusion test kaydedildi")
