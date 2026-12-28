#!/usr/bin/env python3
"""Content-level filtering: redline, finance/consumer noise, minor languages, GitHub CI spam."""

from __future__ import annotations

import re

REDLINE_TERMS = (
    "bluev", "bluev.fun", "币圈", "pump.fun", "合约带单", "炒股荐股",
    "色情", "赌博", "博彩", "棋牌", "约炮", "裸聊", "porn", "xxx",
    "casino", "gambling", "memecoin pump", "crypto signal", "空投", "打新",
)

FINANCE_CONSUMER_NOISE_TERMS = (
    # Finance / A-share / HK-share / domestic stock announcements
    "a股", "港股", "st股", "*st", "退市", "复牌", "停牌", "涨停", "跌停",
    "白酒", "金饰", "黄金饰品", "要约收购", "资本公积金", "股份回购",
    "营养品召回", "奶粉召回", "食品召回", "沪指", "深成指", "创业板指",
    "茅台", "五粮液", "股东减持", "股东增持", "质押股份", "实控人",
    "借壳上市", "定向增发", "可转债", "新股申购", "龙虎榜", "盘中拉升",
    "午评", "收评", "早盘", "尾盘", "业绩预亏", "业绩快报", "基金分红",
    "房企", "楼市", "理财产品", "信托计划",
    # Secondhand / deals / lifestyle / weather / sports / entertainment / hiring
    "二手", "闲鱼", "清仓", "特价促销", "优惠券", "满减", "团购", "薅羊毛",
    "白菜价", "招聘广告", "诚聘", "急招", "天气预报", "暴雨预警", "台风预警",
    "交通事故", "刑事案件", "明星八卦", "美食探店", "食谱", "家居装修",
    "宠物领养", "育儿", "black friday deal", "cyber monday deal", "promo code",
    "coupon code", "best deals on", "gift guide", "secondhand", "refurbished deal",
    "we're hiring", "now hiring", "weather forecast", "box office", "match highlights",
)

# Non-English / non-Chinese script ranges: Kana, Hangul, Cyrillic, Arabic, Thai, Devanagari, Hebrew, Greek
MINOR_SCRIPT_RE = re.compile(
    r"[\u3040-\u30ff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff\u0e00-\u0e7f\u0900-\u097f\u0590-\u05ff\u0370-\u03ff]"
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
WORD_RE = re.compile(r"[a-zA-Z\u00c0-\u024f]+")

EURO_STOPWORDS = {
    "fr": {"les", "des", "une", "dans", "pour", "avec", "sur", "est", "sont", "chez", "aux", "cette", "mais", "nous", "vous", "être", "fait", "aussi"},
    "de": {"der", "die", "das", "und", "mit", "für", "auf", "ein", "eine", "ist", "sind", "nicht", "von", "zum", "zur", "über", "wird", "auch", "noch", "sich"},
    "es": {"los", "las", "del", "para", "con", "por", "una", "como", "más", "pero", "entre", "sobre", "está", "son", "este", "esta", "todo", "desde"},
    "pt": {"dos", "das", "para", "com", "uma", "não", "mais", "pelo", "pela", "está", "são", "como", "entre", "sobre", "esse", "esta", "também"},
    "it": {"della", "delle", "degli", "nel", "nella", "che", "con", "per", "una", "sono", "più", "anche", "come", "questo", "questa", "tutti"},
    "nl": {"het", "een", "van", "voor", "met", "niet", "zijn", "wordt", "aan", "ook", "naar", "maar", "deze", "meer", "uit"},
    "pl": {"się", "nie", "jest", "przez", "oraz", "jako", "dla", "które", "będzie", "tego", "można", "tylko"},
}

GITHUB_CI_NOISE_RE = re.compile(
    r"(ciflow/|viable/strict/|trunk/[0-9a-f]{10,}|nightly|canary|dev-\d+|alpha\.\d+|beta\.\d+|rc\.\d+|-alpha\.|-beta\.|-rc\.|snapshot-\d+|build-\d{5,})",
    re.IGNORECASE,
)
GITHUB_REPO_RE = re.compile(r"https?://(?:www\.)?github\.com/([^/]+/[^/]+)/(?:releases|tags)", re.IGNORECASE)


def is_minor_language(title: str) -> bool:
    """Reject Japanese, Korean, Russian, Arabic, and non-English European titles."""
    if not title:
        return False
    if MINOR_SCRIPT_RE.search(title):
        return True
    if CJK_RE.search(title):
        return False
    words = [w.lower() for w in WORD_RE.findall(title)]
    if len(words) < 3:
        return False
    word_set = set(words)
    for stop_set in EURO_STOPWORDS.values():
        hits = len(word_set & stop_set)
        if hits >= 2:
            # Guard against short English borrowings like 'de' / 'per' / 'con'
            if hits >= 3 or any(w in word_set for w in stop_set if len(w) >= 4 or not w.isascii()):
                return True
    return False


def is_github_ci_noise(title: str, url: str = "") -> bool:
    """Reject noisy CI/nightly/canary/alpha/rc GitHub release builds."""
    if not title:
        return False
    is_gh = "github.com/" in (url or "").lower()
    if is_gh and GITHUB_CI_NOISE_RE.search(title):
        return True
    if re.search(r"(ciflow/|viable/strict/|trunk/[0-9a-f]{10,})", title, re.IGNORECASE):
        return True
    return False


def github_repo_key(url: str) -> str | None:
    """Return lowercase 'owner/repo' if URL is a GitHub release/tag link."""
    m = GITHUB_REPO_RE.match((url or "").strip())
    return m.group(1).lower() if m else None


def is_redline(*parts: str) -> bool:
    """Return True if any text hits redline or finance/consumer/lifestyle noise."""
    blob = " ".join(p for p in parts if p).lower()
    return any(term in blob for term in REDLINE_TERMS) or any(
        term in blob for term in FINANCE_CONSUMER_NOISE_TERMS
    )


def should_drop_item(title: str, summary: str, url: str, source_name: str) -> bool:
    """Unified item-level content filter."""
    if not title or not url:
        return True
    if is_minor_language(title):
        return True
    if is_github_ci_noise(title, url):
        return True
    if is_redline(title, summary, url, source_name):
        return True
    return False
