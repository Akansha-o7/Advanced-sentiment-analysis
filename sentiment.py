"""
Sentiment analysis service.
Provides:
  • VADER  – rule-based, fast, good for short English text
  • BERT   – transformer-based multilingual model
  • Hybrid – combines both for final label + score
"""

import re
import logging
from typing import Optional
from functools import lru_cache

from backend.config import (
    VADER_POSITIVE_THRESHOLD,
    VADER_NEGATIVE_THRESHOLD,
    ANGER_KEYWORDS,
    BERT_MODEL_NAME,
    BERT_MAX_LENGTH,
)

logger = logging.getLogger(__name__)

# ── VADER Setup ────────────────────────────────────────────────────────────────
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _vader = SentimentIntensityAnalyzer()
    _VADER_AVAILABLE = True
    logger.info("VADER loaded successfully.")
except ImportError:
    _VADER_AVAILABLE = False
    logger.warning("vaderSentiment not installed – VADER disabled.")

# ── BERT Setup ─────────────────────────────────────────────────────────────────
_bert_pipeline = None
_BERT_AVAILABLE = False

def _load_bert():
    """Lazy-load the BERT pipeline to avoid blocking startup."""
    global _bert_pipeline, _BERT_AVAILABLE
    if _bert_pipeline is not None:
        return
    try:
        from transformers import pipeline
        _bert_pipeline = pipeline(
            "sentiment-analysis",
            model=BERT_MODEL_NAME,
            truncation=True,
            max_length=BERT_MAX_LENGTH,
        )
        _BERT_AVAILABLE = True
        logger.info("BERT pipeline loaded: %s", BERT_MODEL_NAME)
    except Exception as exc:
        _BERT_AVAILABLE = False
        logger.warning("BERT not available: %s", exc)


# ── Label Utilities ────────────────────────────────────────────────────────────

_STAR_MAP = {
    "1 star":  "negative",
    "2 stars": "negative",
    "3 stars": "neutral",
    "4 stars": "positive",
    "5 stars": "positive",
}


def _is_angry(text: str) -> bool:
    """Return True if the text contains strong anger keywords."""
    lower = text.lower()
    return any(kw in lower for kw in ANGER_KEYWORDS)


def _vader_label(compound: float, text: str) -> str:
    if compound >= VADER_POSITIVE_THRESHOLD:
        return "positive"
    if compound <= VADER_NEGATIVE_THRESHOLD:
        return "angry" if _is_angry(text) else "negative"
    return "neutral"


def _bert_label_from_stars(raw_label: str) -> str:
    return _STAR_MAP.get(raw_label.lower(), "neutral")


# ── Public API ─────────────────────────────────────────────────────────────────

def analyze_vader(text: str) -> dict:
    """
    Run VADER on text.
    Returns dict with keys: compound, pos, neu, neg, label.
    """
    if not _VADER_AVAILABLE:
        return {"compound": 0.0, "pos": 0.0, "neu": 1.0, "neg": 0.0, "label": "neutral", "available": False}

    scores = _vader.polarity_scores(text)
    label  = _vader_label(scores["compound"], text)
    return {**scores, "label": label, "available": True}


def analyze_bert(text: str) -> dict:
    """
    Run BERT sentiment pipeline on text.
    Returns dict with keys: label, score, available.
    """
    _load_bert()  # lazy init
    if not _BERT_AVAILABLE or _bert_pipeline is None:
        return {"label": "neutral", "score": 0.5, "available": False}

    try:
        # Truncate to first 512 chars to keep inference fast
        result     = _bert_pipeline(text[:512])[0]
        bert_label = _bert_label_from_stars(result["label"])
        # Map to 'angry' if warranted
        if bert_label == "negative" and _is_angry(text):
            bert_label = "angry"
        return {"label": bert_label, "score": float(result["score"]), "available": True}
    except Exception as exc:
        logger.error("BERT inference failed: %s", exc)
        return {"label": "neutral", "score": 0.5, "available": False}


def analyze_hybrid(text: str) -> dict:
    """
    Hybrid sentiment: combines VADER + BERT.
    Strategy:
      • If BERT available  → weight BERT 60%, VADER 40%
      • If only VADER      → use VADER exclusively
      • Angry override     → if VADER says negative AND anger keywords present
    Returns a unified result dict.
    """
    vader_res = analyze_vader(text)
    bert_res  = analyze_bert(text)

    vader_label = vader_res["label"]
    bert_label  = bert_res["label"]

    # Convert label → numeric score for averaging
    _label_score = {"positive": 1.0, "neutral": 0.5, "negative": 0.0, "angry": -0.2}

    if bert_res["available"]:
        # Weighted combination
        vader_numeric = _label_score.get(vader_label, 0.5)
        bert_numeric  = bert_res["score"] if bert_label == "positive" else (1 - bert_res["score"])
        combined      = 0.4 * vader_numeric + 0.6 * bert_numeric

        if combined >= 0.6:
            final_label = "positive"
        elif combined <= 0.25:
            final_label = "angry" if _is_angry(text) else "negative"
        else:
            final_label = "neutral"

        final_score = combined
    else:
        final_label = vader_label
        # Normalise VADER compound (-1..1) → (0..1)
        final_score = (vader_res["compound"] + 1) / 2

    # Angry override
    if _is_angry(text) and final_label == "negative":
        final_label = "angry"

    return {
        "vader":       vader_res,
        "bert":        bert_res,
        "final_label": final_label,
        "final_score": round(final_score, 4),
    }


def batch_analyze(reviews: list[dict], text_key: str = "text") -> list[dict]:
    """
    Analyze a list of review dicts in-place, adding 'sentiment' key to each.
    """
    for review in reviews:
        raw_text = review.get(text_key, "")
        if not raw_text:
            continue
        sentiment = analyze_hybrid(raw_text)
        review["sentiment"] = sentiment
        review["final_label"] = sentiment["final_label"]
        review["final_score"] = sentiment["final_score"]
    return reviews
