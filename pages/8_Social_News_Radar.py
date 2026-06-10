"""Social News Radar — ücretsiz kaynaklardan sinyal toplama."""

import streamlit as st
from datetime import datetime, timedelta

from modules.page_helpers import render_brand_selector
from modules.social_news_radar import collect_from_sources, get_available_sources

st.set_page_config(page_title="Social News Radar — MonitorQA TR", layout="wide")
st.title("Social News Radar")

st.warning(
    "X/Twitter, Instagram, LinkedIn ve TikTok için scraping/API yapılmaz. "
    "Bu platformlar yalnızca Talkwalker export veya manuel import ile desteklenir."
)

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

sources_info = get_available_sources()
st.subheader("Kaynaklar")
selected_sources = []
cols = st.columns(3)
for i, (key, info) in enumerate(sources_info.items()):
    with cols[i % 3]:
        disabled = not info["available"]
        label = info["name"]
        if info.get("needs_key") and not info["available"]:
            label += " (API key gerekli — pasif)"
        if st.checkbox(label, value=info["available"] and key in ("gdelt", "rss"), disabled=disabled, key=f"src_{key}"):
            selected_sources.append(key)

c1, c2 = st.columns(2)
with c1:
    start_date = st.date_input("Başlangıç", value=datetime.now() - timedelta(days=7))
with c2:
    end_date = st.date_input("Bitiş", value=datetime.now())

rss_url = st.text_input("RSS feed URL (Google/Talkwalker Alerts)", placeholder="https://...")
manual_url = st.text_input("Manuel URL import", placeholder="https://...")
subreddit = st.text_input("Reddit subreddit (opsiyonel)", placeholder="turkey")

if st.button("Tara", type="primary"):
    if not selected_sources:
        st.error("En az bir kaynak seçin.")
    else:
        with st.spinner("Kaynaklardan içerik toplanıyor..."):
            result = collect_from_sources(
                brand_id,
                selected_sources,
                start_date=datetime.combine(start_date, datetime.min.time()),
                end_date=datetime.combine(end_date, datetime.max.time()),
                rss_url=rss_url or None,
                manual_url=manual_url or None,
                subreddit=subreddit or None,
            )
        st.success(f"{result['collected']} içerik toplandı (Batch #{result.get('batch_id')})")
        for err in result.get("errors", []):
            st.error(err)
        for warn in result.get("warnings", []):
            st.warning(warn)
