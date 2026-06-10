"""MonitorQA TR — Ana uygulama giriş noktası."""

import streamlit as st

from modules.db import init_db
from modules.utils import COLOR_CRISIS, COLOR_NEGATIVE, COLOR_NEUTRAL, COLOR_POSITIVE, COLOR_REVIEW

st.set_page_config(
    page_title="MonitorQA TR",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()

if "active_brand_id" not in st.session_state:
    st.session_state.active_brand_id = None

st.markdown(
    """
    <style>
    .metric-card { padding: 1rem; border-radius: 0.5rem; background: #f8f9fa; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("MonitorQA TR")
st.caption("Monitoring specialist QA ve productivity platformu — local-first, ücretsiz")

st.markdown(
    f"""
    **Renk kodları:** 
    <span style="color:{COLOR_POSITIVE}">Pozitif</span> · 
    <span style="color:{COLOR_NEGATIVE}">Negatif</span> · 
    <span style="color:{COLOR_NEUTRAL}">Nötr</span> · 
    <span style="color:{COLOR_REVIEW}">Manual Review</span> · 
    <span style="color:{COLOR_CRISIS}">Kriz</span>
    """,
    unsafe_allow_html=True,
)

st.info(
    "Sol menüden sayfalara geçebilirsiniz. Önerilen akış: "
    "**Firma Profilleri** → **CSV/XLSX Import** → **Exclusion QA** → "
    "**Sentiment QA** → **Manual Review** → **Report Builder**"
)

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown("### 🏢 Firma Profili")
    st.write("Marka takip profili ve keyword listelerini oluşturun.")
with col2:
    st.markdown("### 📥 Veri Import")
    st.write("Talkwalker CSV/XLSX export veya ücretsiz kaynaklardan veri alın.")
with col3:
    st.markdown("### 📋 Rapor")
    st.write("Günlük/haftalık/aylık monitoring raporu taslağı üretin.")

st.warning(
    "Bu araç Talkwalker veya GAIA'nın yerine geçmez. "
    "Monitoring specialist için QA ve productivity aracıdır. "
    "X/Instagram/LinkedIn/TikTok scraping yapılmaz."
)
