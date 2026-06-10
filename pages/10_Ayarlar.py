"""Uygulama ayarları."""

import shutil
import streamlit as st
from datetime import datetime
from pathlib import Path

from modules.db import DB_PATH, backup_db
from modules.utils import ROOT_DIR, get_setting, set_setting, safe_json_loads, safe_json_dumps

st.set_page_config(page_title="Ayarlar — MonitorQA TR", layout="wide")
st.title("Ayarlar")

st.subheader("Sentiment Model")
hf_enabled = st.toggle("Hugging Face Turkish BERT modeli", value=get_setting("hf_sentiment_enabled", "false") == "true")
hf_path = st.text_input("HF model yolu", value=get_setting("hf_model_path", "savasy/bert-base-turkish-sentiment-cased"))
st.caption("transformers/torch yüklü değilse kural tabanlı fallback kullanılır.")

st.subheader("Ollama (Opsiyonel — Lokal LLM)")
ollama_enabled = st.toggle("Ollama aktif", value=get_setting("ollama_enabled", "false") == "true")
ollama_url = st.text_input("Ollama base URL", value=get_setting("ollama_base_url", "http://localhost:11434"))
ollama_model = st.text_input("Ollama model", value=get_setting("ollama_model", "llama3.1:8b"))

st.subheader("API Anahtarları")
st.caption("Tüm API key'ler yalnızca local cihazda saklanır. Cloud LLM kullanılmaz.")

youtube_key = st.text_input("YouTube API Key", value=get_setting("youtube_api_key", ""), type="password")
reddit_id = st.text_input("Reddit Client ID", value=get_setting("reddit_client_id", ""))
reddit_secret = st.text_input("Reddit Client Secret", value=get_setting("reddit_client_secret", ""), type="password")
reddit_ua = st.text_input("Reddit User Agent", value=get_setting("reddit_user_agent", "MonitorQA_TR/0.1"))
bluesky_handle = st.text_input("Bluesky Handle", value=get_setting("bluesky_handle", ""))
bluesky_pass = st.text_input("Bluesky App Password", value=get_setting("bluesky_app_password", ""), type="password")
mastodon_url = st.text_input("Mastodon Instance URL", value=get_setting("mastodon_instance_url", ""))
mastodon_token = st.text_input("Mastodon Access Token", value=get_setting("mastodon_access_token", ""), type="password")

st.subheader("RSS Feed Listesi")
feeds = safe_json_loads(get_setting("rss_feeds", "[]"), [])
feed_text = st.text_area("RSS URL'leri (satır başına bir)", value="\n".join(feeds), height=100)
gdelt_enabled = st.toggle("GDELT aktif", value=get_setting("gdelt_enabled", "true") == "true")

if st.button("Ayarları kaydet", type="primary"):
    set_setting("hf_sentiment_enabled", str(hf_enabled).lower())
    set_setting("hf_model_path", hf_path)
    set_setting("ollama_enabled", str(ollama_enabled).lower())
    set_setting("ollama_base_url", ollama_url)
    set_setting("ollama_model", ollama_model)
    set_setting("youtube_api_key", youtube_key)
    set_setting("reddit_client_id", reddit_id)
    set_setting("reddit_client_secret", reddit_secret)
    set_setting("reddit_user_agent", reddit_ua)
    set_setting("bluesky_handle", bluesky_handle)
    set_setting("bluesky_app_password", bluesky_pass)
    set_setting("mastodon_instance_url", mastodon_url)
    set_setting("mastodon_access_token", mastodon_token)
    set_setting("gdelt_enabled", str(gdelt_enabled).lower())
    new_feeds = [l.strip() for l in feed_text.splitlines() if l.strip()]
    set_setting("rss_feeds", safe_json_dumps(new_feeds))
    st.success("Ayarlar kaydedildi")

st.divider()
st.subheader("Bakım")

if st.button("Cache temizle"):
    cache_dir = ROOT_DIR / "data" / "cache"
    count = 0
    for f in cache_dir.glob("*"):
        if f.is_file():
            f.unlink()
            count += 1
    st.info(f"{count} cache dosyası silindi")

if st.button("Veritabanı yedekle"):
    dest = ROOT_DIR / "data" / "exports" / f"monitorqa_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    backup_db(dest)
    st.success(f"Yedek: {dest}")
    st.download_button("Yedek indir", data=dest.read_bytes(), file_name=dest.name)

st.info(
    "**Veri gizliliği:** Tüm müşteri verisi local SQLite DB'de kalır. "
    "Varsayılan olarak hiçbir veri cloud LLM servislerine gönderilmez."
)
