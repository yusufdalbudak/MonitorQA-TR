"""Boolean query builder."""

import streamlit as st

from modules.boolean_builder import build_query
from modules.brand_profiles import get_keyword_lists
from modules.models import QueryPlatform
from modules.page_helpers import render_brand_selector

st.set_page_config(page_title="Query Builder — MonitorQA TR", layout="wide")
st.title("Query Builder")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

keywords = get_keyword_lists(brand_id)

platform = st.selectbox(
    "Platform tipi",
    list(QueryPlatform),
    format_func=lambda x: {
        QueryPlatform.TALKWALKER_FULL: "Talkwalker Full Query",
        QueryPlatform.TALKWALKER_ALERTS: "Talkwalker Alerts Query",
        QueryPlatform.GENERIC: "Generic Boolean Query",
        QueryPlatform.GOOGLE_ALERTS: "Google Alerts Query",
    }[x],
)

c1, c2 = st.columns(2)
with c1:
    include_text = st.text_area("Include", value="\n".join(keywords["include"]), height=150)
    exclude_text = st.text_area("Exclude", value="\n".join(keywords["exclude"]), height=150)
with c2:
    exception_text = st.text_area("Exception", value="\n".join(keywords["exception"]), height=150)
    competitor_text = st.text_area("Rakip", value="\n".join(keywords.get("competitor", [])), height=150)

include = [l.strip() for l in include_text.splitlines() if l.strip()]
exclude = [l.strip() for l in exclude_text.splitlines() if l.strip()]
exceptions = [l.strip() for l in exception_text.splitlines() if l.strip()]
competitors = [l.strip() for l in competitor_text.splitlines() if l.strip()]

if st.button("Query üret", type="primary"):
    result = build_query(include, exclude, exceptions, platform, competitors)
    st.subheader("Üretilen Query")
    st.code(result.query, language=None)

    st.metric("Clause sayısı", result.clause_count)

    if result.warnings:
        st.subheader("Query Risk Analizi")
        for w in result.warnings:
            color = {"yüksek": "error", "orta": "warning", "düşük": "info"}.get(w.level, "info")
            getattr(st, color)(f"[{w.level.upper()}] {w.message}")

    if result.split_queries:
        st.subheader("Query Parçalama Önerisi")
        for i, sq in enumerate(result.split_queries, 1):
            st.markdown(f"**Parça {i}:**")
            st.code(sq, language=None)

    st.download_button("Query indir", data=result.query, file_name="query.txt")
