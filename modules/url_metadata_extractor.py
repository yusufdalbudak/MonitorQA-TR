"""Public URL metadata extractor — no aggressive scraping."""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from modules.models import MentionDraft, SourceType


def _check_robots(url: str, user_agent: str = "MonitorQA_TR") -> bool:
    try:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(user_agent, url)
    except Exception:
        return True


def fetch_url(url: str) -> tuple[Optional[MentionDraft], Optional[str]]:
    if not url or not url.strip():
        return None, "URL boş"

    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    if not _check_robots(url):
        return None, "robots.txt bu URL için erişime izin vermiyor"

    try:
        resp = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "MonitorQA_TR/0.1 (metadata only)"},
            allow_redirects=True,
        )
        if resp.status_code == 401 or resp.status_code == 403:
            return None, "Login gerektiren veya erişim engelli sayfa — scrape edilmedi"
        resp.raise_for_status()
    except requests.RequestException as e:
        return None, f"URL erişim hatası: {e}"

    soup = BeautifulSoup(resp.text[:50000], "html.parser")
    title = ""
    description = ""
    canonical = url

    og_title = soup.find("meta", property="og:title")
    if og_title:
        title = og_title.get("content", "")
    if not title and soup.title:
        title = soup.title.string or ""

    og_desc = soup.find("meta", property="og:description")
    if og_desc:
        description = og_desc.get("content", "")
    if not description:
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            description = meta_desc.get("content", "")

    link_canon = soup.find("link", rel="canonical")
    if link_canon and link_canon.get("href"):
        canonical = link_canon["href"]

    domain = urlparse(url).netloc
    draft = MentionDraft(
        title=title.strip(),
        content=description.strip() or title.strip(),
        url=url,
        source_platform=domain,
        source_type=SourceType.MANUAL,
    )
    return draft, None
