"""
Emotion Detection Service  (v2.0)
==================================
Detects emotions from review text using:
  1. Rule-based keyword scoring (always available, fast)
  2. Optional HuggingFace emotion classifier (j-hartmann/emotion-english-distilroberta-base)

Emotions: joy · anger · sadness · fear · surprise · disgust · trust · anticipation
"""

import re
import logging
from collections import defaultdict
from backend.config import EMOTION_KEYWORDS

logger = logging.getLogger(__name__)

# ── Optional transformer emotion model ────────────────────────────────────────
_emo_pipeline = None
_EMO_AVAILABLE = False

def _load_emotion_model():
    """Lazy-load transformer emotion classifier."""
    global _emo_pipeline, _EMO_AVAILABLE
    if _emo_pipeline is not None:
        return
    try:
        from transformers import pipeline
        _emo_pipeline = pipeline(
            "text-classification",
            model="j-hartmann/emotion-english-distilroberta-base",
            top_k=None,
            truncation=True,
            max_length=512,
        )
        _EMO_AVAILABLE = True
        logger.info("Emotion transformer model loaded.")
    except Exception as exc:
        _EMO_AVAILABLE = False
        logger.warning("Emotion model not available (%s) – using rule-based fallback.", exc)


# ── Rule-based emotion scoring ─────────────────────────────────────────────────

def _rule_based_emotions(text: str) -> dict[str, float]:
    """
    Score each emotion by counting keyword matches,
    then normalise to sum = 1.0.
    Returns dict: {emotion: score (0.0–1.0), ...}
    """
    text_lower = text.lower()
    raw: dict[str, int] = defaultdict(int)

    for emotion, keywords in EMOTION_KEYWORDS.items():
        for kw in keywords:
            # Use word-boundary matching for single words
            pattern = r'\b' + re.escape(kw) + r'\b'
            matches = len(re.findall(pattern, text_lower))
            raw[emotion] += matches

    total = sum(raw.values())
    if total == 0:
        # Default: mild neutral-joy
        return {e: (0.15 if e == "joy" else 0.0) for e in EMOTION_KEYWORDS}

    normalised = {e: round(raw[e] / total, 4) for e in EMOTION_KEYWORDS}
    return normalised


def _transformer_emotions(text: str) -> dict[str, float]:
    """
    Use transformer model for emotion scoring.
    Returns same format as _rule_based_emotions.
    """
    _load_emotion_model()
    if not _EMO_AVAILABLE or _emo_pipeline is None:
        return _rule_based_emotions(text)

    try:
        results = _emo_pipeline(text[:512])
        # results is a list of [{label, score}, ...]
        if isinstance(results, list) and isinstance(results[0], list):
            results = results[0]

        # Map model labels → our emotion keys
        label_map = {
            "joy":        "joy",
            "anger":      "anger",
            "sadness":    "sadness",
            "fear":       "fear",
            "surprise":   "surprise",
            "disgust":    "disgust",
            "neutral":    "trust",      # map neutral→trust for our scheme
        }
        scores: dict[str, float] = {e: 0.0 for e in EMOTION_KEYWORDS}
        for item in results:
            mapped = label_map.get(item["label"].lower(), "trust")
            scores[mapped] = max(scores[mapped], round(float(item["score"]), 4))
        return scores

    except Exception as exc:
        logger.warning("Transformer emotion failed: %s – falling back.", exc)
        return _rule_based_emotions(text)


# ── Public API ─────────────────────────────────────────────────────────────────

def detect_emotions(text: str) -> dict:
    """
    Main entry point for emotion detection.
    Returns:
        {
            "scores":    {emotion: float, ...},
            "dominant":  "joy",
            "top3":      [("joy", 0.6), ("trust", 0.2), ("surprise", 0.1)],
            "method":    "transformer" | "rule_based",
        }
    """
    if not text or not text.strip():
        return _empty_emotions()

    # Try transformer; fall back to rule-based
    _load_emotion_model()
    if _EMO_AVAILABLE:
        scores = _transformer_emotions(text)
        method = "transformer"
    else:
        scores = _rule_based_emotions(text)
        method = "rule_based"

    # Sort by score descending
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    dominant = ranked[0][0] if ranked[0][1] > 0 else "neutral"
    top3 = [(e, s) for e, s in ranked[:3] if s > 0]

    return {
        "scores":   scores,
        "dominant": dominant,
        "top3":     top3,
        "method":   method,
    }


def _empty_emotions() -> dict:
    return {
        "scores":   {e: 0.0 for e in EMOTION_KEYWORDS},
        "dominant": "neutral",
        "top3":     [],
        "method":   "rule_based",
    }


def batch_detect_emotions(reviews: list[dict], text_key: str = "text") -> list[dict]:
    """Add 'emotions' key to each review dict in-place."""
    for r in reviews:
        text = r.get(text_key, "")
        if text:
            r["emotions"] = detect_emotions(text)
            r["dominant_emotion"] = r["emotions"]["dominant"]
    return reviews
