"""Dashboard — genel bakış ve KPI kartları."""

import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import datetime, timedelta

from modules.db import db_session
from modules.page_helpers import render_brand_selector
from modules.utils import format_pct, sentiment_color

st.set_page_config(page_title="Dashboard — MonitorQA TR", layout="wide")
st.title("Dashboard")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

col_f1, col_f2, col_f3, col_f4 = st.columns(4)
with col_f1:
    date_start = st.date_input("Başlangıç", value=datetime.now() - timedelta(days=30))
with col_f2:
    date_end = st.date_input("Bitiş", value=datetime.now())
with col_f3:
    source_filter = st.text_input("Kaynak filtresi", placeholder="Boş = tümü")
with col_f4:
    sentiment_filter = st.selectbox("Sentiment", ["Tümü", "pozitif", "negatif", "nötr", "belirsiz"])

review_filter = st.selectbox(
    "Review Status",
    ["Tümü", "new", "manual_review", "include", "exclude", "report_candidate", "reviewed"],
)

query = "SELECT * FROM mentions WHERE brand_id = ? AND date(published_at) >= date(?) AND date(published_at) <= date(?)"
params: list = [brand_id, str(date_start), str(date_end)]

if source_filter:
    query += " AND source_platform LIKE ?"
    params.append(f"%{source_filter}%")
if sentiment_filter != "Tümü":
    query += " AND (local_sentiment = ? OR final_sentiment = ?)"
    params.extend([sentiment_filter, sentiment_filter])
if review_filter != "Tümü":
    query += " AND review_status = ?"
    params.append(review_filter)

with db_session() as conn:
    rows = conn.execute(query, params).fetchall()

if not rows:
    st.info("Seçilen filtrelere uygun mention bulunamadı. CSV import yapın veya filtreleri genişletin.")
    st.stop()

df = pd.DataFrame([dict(r) for r in rows])
if df.empty or "local_sentiment" not in df.columns:
    st.info("Gösterilecek veri yok.")
    st.stop()
total = len(df)

sentiments = df["local_sentiment"].fillna("nötr")
neg = (sentiments == "negatif").sum()
pos = (sentiments == "pozitif").sum()
neu = total - neg - pos

manual_review = (df["review_status"].isin(["new", "manual_review"])).sum()
excluded = (df["review_status"] == "exclude").sum()
high_crisis = (df["crisis_score"].astype(float) >= 60).sum()
top_topic = df["topic_category"].mode().iloc[0] if not df["topic_category"].empty else "—"
today = datetime.now().strftime("%Y-%m-%d")
today_count = df[df["published_at"].astype(str).str.startswith(today)].shape[0] if "published_at" in df else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Toplam Mention", total)
c2.metric("Negatif Oran", format_pct(neg, total))
c3.metric("Pozitif Oran", format_pct(pos, total))
c4.metric("Nötr Oran", format_pct(neu, total))
c5.metric("Manual Review", manual_review)

c6, c7, c8, c9 = st.columns(4)
c6.metric("Exclude Edilen", excluded)
c7.metric("Yüksek Kriz Skoru", high_crisis)
c8.metric("En Yoğun Tema", top_topic)
c9.metric("Bugünkü Mention", today_count)

g1, g2 = st.columns(2)
with g1:
    if "published_at" in df.columns and df["published_at"].notna().any():
        df["pub_date"] = pd.to_datetime(df["published_at"], errors="coerce").dt.date
        daily = df.groupby("pub_date").size().reset_index(name="count")
        fig = px.line(daily, x="pub_date", y="count", title="Günlük Mention Trendi")
        st.plotly_chart(fig, use_container_width=True)

with g2:
    sent_counts = sentiments.value_counts().reset_index()
    sent_counts.columns = ["sentiment", "count"]
    fig2 = px.pie(sent_counts, names="sentiment", values="count", title="Sentiment Dağılımı",
                  color="sentiment", color_discrete_map={
                      "pozitif": "#27AE60", "negatif": "#E74C3C", "nötr": "#7F8C8D", "belirsiz": "#E67E22"
                  })
    st.plotly_chart(fig2, use_container_width=True)

g3, g4, g5 = st.columns(3)
with g3:
    topic_counts = df["topic_category"].value_counts().head(10).reset_index()
    topic_counts.columns = ["tema", "count"]
    st.plotly_chart(px.bar(topic_counts, x="tema", y="count", title="Tema Dağılımı"), use_container_width=True)

with g4:
    src_counts = df["source_platform"].value_counts().head(8).reset_index()
    src_counts.columns = ["kaynak", "count"]
    st.plotly_chart(px.bar(src_counts, x="kaynak", y="count", title="Kaynak Dağılımı"), use_container_width=True)

with g5:
    crisis_df = df[df["crisis_score"].astype(float) >= 30].nlargest(10, "crisis_score")
    if not crisis_df.empty:
        st.subheader("Kriz Skoru Yüksek İçerikler")
        for _, row in crisis_df.iterrows():
            st.markdown(
                f"**{row.get('crisis_score', 0):.0f}** — "
                f"{(row.get('content') or row.get('title') or '')[:80]}"
            )
    else:
        st.info("Kriz skoru yüksek içerik yok.")
