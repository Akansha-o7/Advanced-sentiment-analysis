"""
Text pre-processing utilities.
Handles cleaning, normalisation, language detection, and basic translation
for English, Hindi, Punjabi, and Hinglish inputs.
"""

import re
import unicodedata
from typing import Optional

# Optional heavy deps – gracefully degrade if not installed
try:
    from langdetect import detect as _langdetect
    _LANG_DETECT_AVAILABLE = True
except ImportError:
    _LANG_DETECT_AVAILABLE = False

try:
    from deep_translator import GoogleTranslator
    _TRANSLATE_AVAILABLE = True
except ImportError:
    _TRANSLATE_AVAILABLE = False


# ── Language Detection ─────────────────────────────────────────────────────────

_HINDI_CHARS   = re.compile(r'[\u0900-\u097F]')
_PUNJABI_CHARS = re.compile(r'[\u0A00-\u0A7F]')

_HINGLISH_WORDS = {
    "nahi", "hai", "tha", "kar", "acha", "bahut", "bohot", "bilkul",
    "theek", "mast", "sahi", "bekaar", "zabardast", "accha", "kuch",
    "matlab", "waise", "hoga", "karna", "karo", "yaar", "bhai",
}


def detect_language(text: str) -> str:
    """
    Return a language code: 'en', 'hi', 'pa', 'hinglish'.
    Falls back to 'en' on failure.
    """
    if not text or len(text.strip()) < 3:
        return "en"

    if _HINDI_CHARS.search(text):
        return "hi"
    if _PUNJABI_CHARS.search(text):
        return "pa"

    # Hinglish detection (Latin script with Hindi vocabulary)
    tokens = set(re.findall(r'\b\w+\b', text.lower()))
    if len(tokens & _HINGLISH_WORDS) >= 2:
        return "hinglish"

    if _LANG_DETECT_AVAILABLE:
        try:
            code = _langdetect(text)
            if code == "hi":
                return "hi"
            if code in ("pa", "pun"):
                return "pa"
        except Exception:
            pass

    return "en"


# ── Translation ────────────────────────────────────────────────────────────────

def translate_to_english(text: str, source_lang: str) -> str:
    """
    Translate text to English for VADER / BERT analysis.
    Returns original text if translation is unavailable or fails.
    """
    if source_lang == "en":
        return text

    if not _TRANSLATE_AVAILABLE:
        return text   # graceful degradation

    lang_map = {"hi": "hi", "pa": "pa", "hinglish": "hi"}
    src = lang_map.get(source_lang, "auto")

    try:
        translated = GoogleTranslator(source=src, target="en").translate(text)
        return translated or text
    except Exception:
        return text


# ── Cleaning ───────────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    """
    Remove noise while preserving sentiment-bearing tokens.
    Steps:
      1. Unicode normalisation (NFKC)
      2. Strip HTML tags
      3. Collapse whitespace / control chars
      4. Remove URLs and email addresses
      5. Remove excessive punctuation repetition
    """
    if not text:
        return ""

    # 1. Normalise unicode
    text = unicodedata.normalize("NFKC", text)

    # 2. Strip HTML
    text = re.sub(r'<[^>]+>', ' ', text)

    # 3. Remove URLs
    text = re.sub(r'https?://\S+|www\.\S+', ' ', text)

    # 4. Remove emails
    text = re.sub(r'\S+@\S+\.\S+', ' ', text)

    # 5. Collapse repeated punctuation (!!!!! → !)
    text = re.sub(r'([!?.]){2,}', r'\1', text)

    # 6. Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    return text


def normalize_review(text: str) -> str:
    """
    Light normalisation that keeps the original meaning intact
    (lowercase, strip leading/trailing spaces).
    Intentionally does NOT remove stopwords or stem – the NLP models
    perform better on natural sentences.
    """
    return clean_text(text).lower().strip()


# ── Deduplication Helpers ──────────────────────────────────────────────────────

def fingerprint(text: str) -> str:
    """
    Return a short string fingerprint used for near-duplicate detection.
    Takes the first 80 normalised characters.
    """
    return normalize_review(text)[:80]


def deduplicate(reviews: list[dict], key: str = "text") -> list[dict]:
    """
    Remove near-duplicate review dicts based on text fingerprint.
    Preserves first occurrence.
    """
    seen: set[str] = set()
    unique: list[dict] = []
    for r in reviews:
        fp = fingerprint(r.get(key, ""))
        if fp and fp not in seen:
            seen.add(fp)
            unique.append(r)
    return unique
