"""Report Builder — monitoring rapor taslağı."""

import streamlit as st
from datetime import datetime, timedelta
from pathlib import Path

from modules.brand_profiles import get_brand
from modules.models import ReportType
from modules.page_helpers import render_brand_selector
from modules.report_generator import generate_report

st.set_page_config(page_title="Report Builder — MonitorQA TR", layout="wide")
st.title("Report Builder")

brand_id = render_brand_selector()
if not brand_id:
    st.stop()

brand = get_brand(brand_id)
brand_name = brand["display_name"] if brand else "Firma"

report_type = st.selectbox(
    "Rapor türü",
    list(ReportType),
    format_func=lambda x: {"daily": "Günlük", "weekly": "Haftalık", "monthly": "Aylık", "custom": "Özel"}[x.value],
)

today = datetime.now()
if report_type == ReportType.DAILY:
    start, end = today - timedelta(days=1), today
elif report_type == ReportType.WEEKLY:
    start, end = today - timedelta(days=7), today
elif report_type == ReportType.MONTHLY:
    start, end = today - timedelta(days=30), today
else:
    c1, c2 = st.columns(2)
    with c1:
        start = st.date_input("Başlangıç", value=today - timedelta(days=30))
    with c2:
        end = st.date_input("Bitiş", value=today)
    start = datetime.combine(start, datetime.min.time())
    end = datetime.combine(end, datetime.max.time())

if report_type != ReportType.CUSTOM:
    st.info(f"Dönem: {start.strftime('%d.%m.%Y')} — {end.strftime('%d.%m.%Y')}")

if st.button("Rapor üret", type="primary"):
    with st.spinner("Rapor oluşturuluyor..."):
        if report_type != ReportType.CUSTOM:
            result = generate_report(brand_id, brand_name, report_type, start, end)
        else:
            result = generate_report(brand_id, brand_name, report_type, start, end)

    st.success(f"{result['mention_count']} mention ile rapor oluşturuldu")
    st.subheader("Özet")
    st.write(result["summary"])

    for fmt, path_key in [("DOCX", "docx_path"), ("XLSX", "xlsx_path"), ("HTML", "html_path"), ("CSV", "csv_path")]:
        path = Path(result[path_key])
        if path.exists():
            st.download_button(
                f"{fmt} indir",
                data=path.read_bytes(),
                file_name=path.name,
                key=f"dl_{fmt}",
            )
