# MonitorQA TR

Monitoring specialist QA ve productivity platformu — local-first, ücretsiz, Türkçe arayüz.

## MonitorQA TR nedir?

MonitorQA TR, GAIA / Talkwalker gibi platformlarda çalışan monitoring specialistlerin günlük işlerini hızlandırmak için tasarlanmış **local-first** bir QA ve productivity aracıdır:

- Talkwalker CSV/XLSX export import ve kolon mapping
- Türkçe Boolean query üretimi (Talkwalker, Google Alerts)
- Include / exclude / exception keyword yönetimi
- Exclusion filtresi simülasyonu ve yanlış exclude risk tespiti
- Türkçe sentiment QA (Talkwalker vs local karşılaştırma)
- Tematik kategorilendirme, kriz skorlama, duplicate gruplama
- Manual review queue
- Social News Radar (GDELT, RSS, opsiyonel Reddit/YouTube/Bluesky/Mastodon)
- Günlük/haftalık/aylık rapor taslağı (DOCX, XLSX, HTML, CSV)

## Ne değildir?

- Talkwalker, GAIA veya başka bir commercial social listening platformunun **yerine geçmez**
- X/Twitter, Instagram, LinkedIn, TikTok için **scraping yapılmaz**
- Cloud LLM (OpenAI, Gemini, Claude) varsayılan olarak **kullanılmaz**
- Ücretli API, SaaS veya cloud database **gerektirmez**

## Kurulum

```bash
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows

pip install -r requirements.txt
cp .env.example .env        # opsiyonel API key'ler
```

## Çalıştırma

```bash
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` açılır. SQLite veritabanı ilk çalıştırmada `data/monitorqa.db` olarak otomatik oluşur.

## Örnek kullanım senaryosu (CarrefourSA)

1. **Firma Profilleri** → "CarrefourSA şablonundan oluştur"
2. **CSV/XLSX Import** → `data/uploads/sample_carrefoursa_mentions.csv` yükle → Import et
3. **Exclusion QA** → Simülasyon çalıştır → Paris/Fransa içerikleri düşük risk, kasa şikayeti yüksek risk
4. **Sentiment QA** → Talkwalker vs local karşılaştırmasını incele
5. **Manual Review** → Riskli içeriklere dahil/exclude/rapora al aksiyonu ver
6. **Report Builder** → Haftalık rapor üret → DOCX/XLSX/HTML indir

## API key ayarları (opsiyonel)

| Kaynak | Gerekli mi? | Not |
|--------|-------------|-----|
| GDELT | Hayır | Ücretsiz, API key yok |
| RSS (Google Alerts) | Hayır | Feed URL yeterli |
| Reddit | Evet | OAuth client id/secret |
| YouTube | Evet | Ücretsiz kota sınırlı |
| Bluesky | Hayır | Public endpoint; auth opsiyonel |
| Mastodon | Kısmen | Instance URL; token gerekebilir |
| Hugging Face BERT | Hayır | transformers+torch opsiyonel |
| Ollama | Hayır | Local LLM, opsiyonel |

API key olmayan modüller pasif kalır; uygulama crash etmez.

## Veri gizliliği

- Tüm müşteri/firma verisi **local cihazda** (`data/monitorqa.db`) kalır
- Varsayılan olarak hiçbir müşteri datası cloud LLM servislerine gönderilmez
- Ollama yalnızca kullanıcı Ayarlar'dan açarsa local'de çalışır

## Testler

```bash
pytest tests/ -v
```

## Proje yapısı

```
app.py                  # Ana giriş
pages/                  # 10 Streamlit sayfası (Türkçe)
modules/                # İş mantığı modülleri
config/                 # YAML sözlükler ve şablonlar
data/                   # DB, uploads, exports, cache
tests/                  # Unit testler
```

## Lisans ve etik sınırlar

- robots.txt ve kaynak kullanım şartlarına saygı duyulur
- Login gerektiren sayfalar scrape edilmez
- Rate limit'lere uyulur
- Platform ticari social listening araçlarının yerine değil, specialist QA aracı olarak tasarlanmıştır
