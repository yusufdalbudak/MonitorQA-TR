"""CSV/XLSX import sayfası."""

import streamlit as st
from pathlib import Path

from modules.csv_importer import guess_column_mapping, import_mentions, read_file
from modules.models import ImportType
from modules.page_helpers import render_brand_selector

st.set_page_config(page_title="CSV/XLSX Import — MonitorQA TR", layout="wide")
st.title("CSV / XLSX Import")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

sample_path = Path(__file__).resolve().parent.parent / "data" / "uploads" / "sample_carrefoursa_mentions.csv"
if sample_path.exists():
    st.download_button(
        "Örnek CarrefourSA CSV indir",
        data=sample_path.read_bytes(),
        file_name="sample_carrefoursa_mentions.csv",
        mime="text/csv",
    )

uploaded = st.file_uploader("CSV veya XLSX dosyası yükle", type=["csv", "xlsx", "xls"])
import_type = st.selectbox(
    "Import tipi",
    [ImportType.TALKWALKER_EXPORT, ImportType.MANUAL_CSV, ImportType.MANUAL_XLSX],
    format_func=lambda x: x.value,
)

if uploaded:
    df = read_file(uploaded, filename=uploaded.name)
    st.subheader("Önizleme")
    st.dataframe(df.head(10), use_container_width=True)

    guessed = guess_column_mapping(list(df.columns))
    st.subheader("Kolon Eşleştirme")
    mapping = {}
    cols = ["—"] + list(df.columns)
    for field in ["title", "content", "url", "source", "author", "published_at", "sentiment", "engagement", "reach"]:
        default = guessed.get(field)
        idx = cols.index(default) if default in cols else 0
        mapping[field] = st.selectbox(field, cols, index=idx, key=f"map_{field}")
        if mapping[field] == "—":
            mapping[field] = None

    if st.button("Import et", type="primary"):
        final_mapping = {k: v for k, v in mapping.items() if v}
        with st.spinner("Import ediliyor..."):
            result = import_mentions(
                df, final_mapping, brand_id,
                import_type=import_type,
                file_name=uploaded.name,
            )
        st.success(f"{result['imported']} mention import edildi (Batch #{result['batch_id']})")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("İşlenen satır", result["rows_processed"])
        m2.metric("Duplicate", result["duplicate_count"])
        m3.metric("Boş içerik", result["empty_count"])
        m4.metric("Türkçe", result["turkish_count"])

        st.subheader("Kaynak dağılımı")
        st.json(result["source_counts"])
        st.subheader("Sentiment dağılımı")
        st.json(result["sentiment_counts"])
