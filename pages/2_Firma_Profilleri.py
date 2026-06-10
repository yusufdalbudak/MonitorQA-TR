"""Firma profilleri yönetimi."""

import streamlit as st

from modules.brand_profiles import (
    create_from_template,
    create_brand,
    delete_brand,
    get_brand,
    get_brand_categories,
    get_keyword_lists,
    list_brands,
    parse_keyword_text,
    set_brand_categories,
    set_keywords,
    update_brand,
)
from modules.models import BrandProfile, KeywordType

st.set_page_config(page_title="Firma Profilleri — MonitorQA TR", layout="wide")
st.title("Firma Profilleri")

if st.button("CarrefourSA şablonundan oluştur", type="primary"):
    try:
        bid = create_from_template("carrefoursa")
        st.session_state.active_brand_id = bid
        st.success(f"CarrefourSA profili oluşturuldu (ID: {bid})")
        st.rerun()
    except Exception as e:
        st.error(str(e))

brands = list_brands()
tab_list, tab_create = st.tabs(["Mevcut Profiller", "Yeni Profil"])

with tab_create:
    with st.form("new_brand"):
        brand_name = st.text_input("Firma adı (slug)", placeholder="carrefoursa")
        display_name = st.text_input("Görünen ad", placeholder="CarrefourSA")
        sector = st.text_input("Sektör", placeholder="Perakende")
        country = st.text_input("Ülke odağı", value="Türkiye")
        notes = st.text_area("Notlar")
        if st.form_submit_button("Oluştur"):
            if brand_name and display_name:
                bid = create_brand(BrandProfile(
                    brand_name=brand_name, display_name=display_name,
                    sector=sector, country_focus=country, notes=notes,
                ))
                st.success(f"Profil oluşturuldu (ID: {bid})")
                st.rerun()
            else:
                st.error("Firma adı ve görünen ad zorunlu.")

with tab_list:
    if not brands:
        st.info("Henüz profil yok.")
    else:
        selected_id = st.selectbox(
            "Profil seç",
            [b["id"] for b in brands],
            format_func=lambda x: next(b["display_name"] for b in brands if b["id"] == x),
        )
        brand = get_brand(selected_id)
        if brand:
            st.subheader(brand["display_name"])
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"**Sektör:** {brand.get('sector') or '—'}")
                st.write(f"**Ülke:** {brand.get('country_focus') or '—'}")
            with c2:
                st.write(f"**Notlar:** {brand.get('notes') or '—'}")

            keywords = get_keyword_lists(selected_id)
            kw_tabs = st.tabs(["Include", "Exclude", "Exception", "Rakip", "Risk", "Kategoriler"])

            type_map = [
                (kw_tabs[0], KeywordType.INCLUDE, "include"),
                (kw_tabs[1], KeywordType.EXCLUDE, "exclude"),
                (kw_tabs[2], KeywordType.EXCEPTION, "exception"),
                (kw_tabs[3], KeywordType.COMPETITOR, "competitor"),
                (kw_tabs[4], KeywordType.RISK, "risk"),
            ]
            for tab, ktype, key in type_map:
                with tab:
                    current = "\n".join(keywords.get(key, []))
                    new_text = st.text_area(f"{key.title()} keywords", value=current, height=200, key=f"kw_{key}")
                    if st.button(f"Kaydet — {key}", key=f"save_{key}"):
                        set_keywords(selected_id, ktype, parse_keyword_text(new_text))
                        st.success("Kaydedildi")
                        st.rerun()

            with kw_tabs[5]:
                cats = get_brand_categories(selected_id)
                cat_text = st.text_area("Kategoriler (satır başına bir)", value="\n".join(cats), height=200)
                if st.button("Kategorileri kaydet"):
                    set_brand_categories(selected_id, parse_keyword_text(cat_text))
                    st.success("Kategoriler kaydedildi")

            if st.button("Profili sil", type="secondary"):
                delete_brand(selected_id)
                st.warning("Profil silindi")
                st.rerun()
