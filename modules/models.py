"""Pydantic models and enums for MonitorQA TR."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class KeywordType(str, Enum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    EXCEPTION = "exception"
    COMPETITOR = "competitor"
    RISK = "risk"
    CATEGORY = "category"


class ImportType(str, Enum):
    TALKWALKER_EXPORT = "talkwalker_export"
    MANUAL_CSV = "manual_csv"
    MANUAL_XLSX = "manual_xlsx"
    RSS = "rss"
    GDELT = "gdelt"
    REDDIT = "reddit"
    YOUTUBE = "youtube"
    BLUESKY = "bluesky"
    MASTODON = "mastodon"
    MANUAL_URL = "manual_url"


class SourceType(str, Enum):
    SOCIAL = "social"
    NEWS = "news"
    BLOG = "blog"
    FORUM = "forum"
    VIDEO = "video"
    RSS = "rss"
    MANUAL = "manual"
    UNKNOWN = "unknown"


class ReviewStatus(str, Enum):
    NEW = "new"
    INCLUDE = "include"
    EXCLUDE = "exclude"
    MANUAL_REVIEW = "manual_review"
    REPORT_CANDIDATE = "report_candidate"
    REVIEWED = "reviewed"


class ReportType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class SentimentLabel(str, Enum):
    POZITIF = "pozitif"
    NEGATIF = "negatif"
    NOTR = "nötr"
    BELIRSIZ = "belirsiz"


class ExclusionRisk(str, Enum):
    DUSUK = "düşük"
    ORTA = "orta"
    YUKSEK = "yüksek"


class QueryPlatform(str, Enum):
    TALKWALKER_FULL = "talkwalker_full"
    TALKWALKER_ALERTS = "talkwalker_alerts"
    GENERIC = "generic"
    GOOGLE_ALERTS = "google_alerts"


class BrandProfile(BaseModel):
    id: Optional[int] = None
    brand_name: str
    display_name: str
    sector: Optional[str] = None
    country_focus: Optional[str] = "Türkiye"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    notes: Optional[str] = None


class BrandKeyword(BaseModel):
    id: Optional[int] = None
    brand_id: int
    keyword: str
    keyword_type: KeywordType
    category_name: Optional[str] = None
    weight: int = 1
    is_active: bool = True
    created_at: Optional[datetime] = None


class ImportedBatch(BaseModel):
    id: Optional[int] = None
    brand_id: int
    source_name: str
    file_name: Optional[str] = None
    import_type: ImportType
    imported_at: Optional[datetime] = None
    row_count: int = 0
    notes: Optional[str] = None


class Mention(BaseModel):
    id: Optional[int] = None
    batch_id: Optional[int] = None
    brand_id: int
    source_platform: Optional[str] = None
    source_type: SourceType = SourceType.UNKNOWN
    title: Optional[str] = None
    content: Optional[str] = None
    original_content: Optional[str] = None
    normalized_content: Optional[str] = None
    url: Optional[str] = None
    canonical_url: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    collected_at: Optional[datetime] = None
    language: Optional[str] = None
    country_hint: Optional[str] = None
    engagement_count: int = 0
    reach: int = 0
    talkwalker_sentiment: Optional[str] = None
    local_sentiment: Optional[str] = None
    final_sentiment: Optional[str] = None
    sentiment_confidence: float = 0.0
    matched_include_keywords: Optional[str] = None
    matched_exclude_keywords: Optional[str] = None
    matched_exception_keywords: Optional[str] = None
    matched_risk_keywords: Optional[str] = None
    relevance_score: float = 0.0
    crisis_score: float = 0.0
    topic_category: Optional[str] = "Diğer"
    duplicate_cluster_id: Optional[str] = None
    review_status: ReviewStatus = ReviewStatus.NEW
    analyst_note: Optional[str] = None


class ExclusionTest(BaseModel):
    id: Optional[int] = None
    brand_id: int
    query_text: Optional[str] = None
    tested_at: Optional[datetime] = None
    total_mentions: int = 0
    excluded_count: int = 0
    high_risk_excluded_count: int = 0
    medium_risk_excluded_count: int = 0
    low_risk_excluded_count: int = 0
    notes: Optional[str] = None


class Report(BaseModel):
    id: Optional[int] = None
    brand_id: int
    report_period_start: Optional[datetime] = None
    report_period_end: Optional[datetime] = None
    report_type: ReportType = ReportType.WEEKLY
    created_at: Optional[datetime] = None
    summary_text: Optional[str] = None
    export_docx_path: Optional[str] = None
    export_xlsx_path: Optional[str] = None
    export_html_path: Optional[str] = None


class AppSetting(BaseModel):
    key: str
    value: str


class MentionDraft(BaseModel):
    """Draft mention from external sources before DB insert."""

    title: Optional[str] = None
    content: str
    url: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    source_platform: Optional[str] = None
    source_type: SourceType = SourceType.UNKNOWN
    engagement_count: int = 0
    reach: int = 0


class NormalizedText(BaseModel):
    original: str
    normalized_content: str
    unaccented_content: str
    emoji_features: dict = Field(default_factory=dict)


class SentimentResult(BaseModel):
    label: SentimentLabel
    confidence: float
    reason: str
    needs_manual_review: bool = False


class ExclusionResult(BaseModel):
    exclusion_candidate: bool
    matched_exclude_keywords: list[str] = Field(default_factory=list)
    matched_exception_keywords: list[str] = Field(default_factory=list)
    exclusion_risk: ExclusionRisk
    recommendation: str
    explanation: str


class RelevanceResult(BaseModel):
    score: float
    reasons: list[str] = Field(default_factory=list)


class CrisisResult(BaseModel):
    score: float
    reasons: list[str] = Field(default_factory=list)
    level: str = "düşük"
