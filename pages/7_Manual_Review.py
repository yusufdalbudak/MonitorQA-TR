"""Manual review queue."""

import streamlit as st

from modules.page_helpers import render_brand_selector
from modules.review_queue import auto_flag_mentions, get_review_queue, update_mention_action

st.set_page_config(page_title="Manual Review — MonitorQA TR", layout="wide")
st.title("Manual Review")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

if st.button("Otomatik flag çalıştır"):
    count = auto_flag_mentions(brand_id)
    st.info(f"{count} mention review queue'ya eklendi")

queue = get_review_queue(brand_id)
if not queue:
    st.success("Review bekleyen içerik yok.")
    st.stop()

st.write(f"**{len(queue)}** içerik review bekliyor")

for item in queue[:20]:
    priority = item.get("review_priority", 0)
    content = (item.get("content") or item.get("title") or "")[:150]
    with st.expander(f"[P:{priority:.0f}] {content}"):
        c1, c2, c3 = st.columns(3)
        c1.write(f"**Sentiment:** {item.get('local_sentiment')}")
        c2.write(f"**Kriz:** {item.get('crisis_score', 0):.0f}")
        c3.write(f"**Relevance:** {item.get('relevance_score', 0):.0f}")
        st.write(f"**Tema:** {item.get('topic_category')}")
        st.write(f"**Kaynak:** {item.get('source_platform')}")

        note = st.text_input("Not", key=f"note_{item['id']}")
        bc1, bc2, bc3, bc4 = st.columns(4)
        if bc1.button("Dahil et", key=f"inc_{item['id']}"):
            update_mention_action(item["id"], "dahil", note=note)
            st.rerun()
        if bc2.button("Exclude et", key=f"exc_{item['id']}"):
            update_mention_action(item["id"], "exclude", note=note)
            st.rerun()
        if bc3.button("Rapora al", key=f"rep_{item['id']}"):
            update_mention_action(item["id"], "rapora_al", note=note)
            st.rerun()
        if bc4.button("Reviewed", key=f"rev_{item['id']}"):
            update_mention_action(item["id"], "reviewed", note=note)
            st.rerun()

        new_sent = st.selectbox("Sentiment düzelt", ["—", "pozitif", "negatif", "nötr"], key=f"sent_{item['id']}")
        new_cat = st.text_input("Kategori düzelt", value=item.get("topic_category", ""), key=f"cat_{item['id']}")
        if st.button("Sentiment/Kategori kaydet", key=f"save_{item['id']}"):
            update_mention_action(
                item["id"], "reviewed",
                sentiment=new_sent if new_sent != "—" else None,
                category=new_cat or None,
                note=note,
            )
            st.rerun()
