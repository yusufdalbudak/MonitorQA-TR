"""Shared Streamlit page helpers."""

from __future__ import annotations

import streamlit as st

from modules.brand_profiles import list_brands


def render_brand_selector(key: str = "brand_id") -> int | None:
    brands = list_brands()
    if not brands:
        st.warning("Henüz firma profili yok. **Firma Profilleri** sayfasından oluşturun.")
        return None

    options = {b["display_name"]: b["id"] for b in brands}
    default_id = st.session_state.get("active_brand_id")
    default_name = next((n for n, i in options.items() if i == default_id), list(options.keys())[0])

    selected = st.selectbox("Firma", list(options.keys()), index=list(options.keys()).index(default_name))
    brand_id = options[selected]
    st.session_state.active_brand_id = brand_id
    return brand_id
