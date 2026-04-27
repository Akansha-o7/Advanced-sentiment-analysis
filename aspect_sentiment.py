"""
Aspect-Based Sentiment Analysis Service  (v2.0)
================================================
Identifies WHAT aspect of an entity (food, service, price, delivery…)
a review is talking about, and the sentiment polarity for that aspect.

Method:
  1. Scan sentence for aspect keywords from config
  2. Run VADER on the sentence containing the aspect keyword
  3. Assign per-aspect sentiment label
"""

import re
import logging
from collections import defaultdict

from backend.config import ASPECT_KEYWORDS
from backend.services.sentiment import analyze_vader

logger = logging.getLogger(__name__)


# ── Sentence splitter ──────────────────────────────────────────────────────────

def _sentences(text: str) -> list[str]:
    """Split text into sentences using basic punctuation rules."""
    parts = re.split(r'(?<=[.!?।])\s+', text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 5]


# ── Core Aspect Detection ──────────────────────────────────────────────────────

def detect_aspects(text: str) -> dict:
    """
    Analyse text for aspect-level sentiment.

    Returns:
        {
            "aspects_found": {"food": "positive", "service": "negative", ...},
            "aspect_scores": {"food": 0.78, "service": 0.12, ...},
            "aspect_sentences": {"food": ["The biryani was amazing!"], ...},
            "dominant_aspect": "food",
        }
    """
    if not text or not text.strip():
        return _empty_aspects()

    text_lower = text.lower()
    sentences  = _sentences(text)

    aspects_found:    dict[str, str]        = {}
    aspect_scores:    dict[str, float]      = {}
    aspect_sentences: dict[str, list[str]]  = defaultdict(list)

    for aspect, keywords in ASPECT_KEYWORDS.items():
        matched_sentences: list[str] = []

        # Find sentences that mention this aspect
        for sent in sentences:
            sent_lower = sent.lower()
            for kw in keywords:
                if re.search(r'\b' + re.escape(kw) + r'\b', sent_lower):
                    matched_sentences.append(sent)
                    break

        # Fallback: check full text if no sentence matched
        if not matched_sentences:
            for kw in keywords:
                if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                    matched_sentences.append(text[:200])  # use first 200 chars
                    break

        if not matched_sentences:
            continue  # aspect not mentioned

        # Compute VADER sentiment for matched sentences
        combined_text = " ".join(matched_sentences)
        vader = analyze_vader(combined_text)
        compound = vader["compound"]

        if compound >= 0.05:
            label = "positive"
        elif compound <= -0.05:
            label = "negative"
        else:
            label = "neutral"

        # Normalise score to 0-1
        score = round((compound + 1) / 2, 4)

        aspects_found[aspect]    = label
        aspect_scores[aspect]    = score
        aspect_sentences[aspect] = matched_sentences[:3]  # keep top 3 evidence sentences

    if not aspects_found:
        return _empty_aspects()

    # Dominant aspect = one with highest absolute compound distance from neutral (0.5)
    dominant = max(aspects_found, key=lambda a: abs(aspect_scores.get(a, 0.5) - 0.5))

    return {
        "aspects_found":    aspects_found,
        "aspect_scores":    aspect_scores,
        "aspect_sentences": dict(aspect_sentences),
        "dominant_aspect":  dominant,
    }


def _empty_aspects() -> dict:
    return {
        "aspects_found":    {},
        "aspect_scores":    {},
        "aspect_sentences": {},
        "dominant_aspect":  "",
    }


# ── Batch processing ───────────────────────────────────────────────────────────

def batch_detect_aspects(reviews: list[dict], text_key: str = "text") -> list[dict]:
    """Add 'aspects' key to each review dict in-place."""
    for r in reviews:
        text = r.get(text_key, "")
        if text:
            r["aspects"] = detect_aspects(text)
    return reviews


# ── Aggregate aspect summary ───────────────────────────────────────────────────

def summarise_aspects(reviews: list[dict]) -> dict:
    """
    Aggregate per-review aspect results into a company-level summary.

    Returns:
        {
            "aspect_name": {
                "positive": 12, "negative": 4, "neutral": 2,
                "avg_score": 0.72, "dominant": "positive"
            },
            ...
        }
    """
    summary: dict[str, dict] = defaultdict(lambda: {
        "positive": 0, "negative": 0, "neutral": 0,
        "scores": [], "dominant": "neutral"
    })

    for r in reviews:
        asp = r.get("aspects", {})
        found  = asp.get("aspects_found", {})
        scores = asp.get("aspect_scores", {})
        for aspect, label in found.items():
            summary[aspect][label] = summary[aspect].get(label, 0) + 1
            if aspect in scores:
                summary[aspect]["scores"].append(scores[aspect])

    # Finalise each aspect
    result: dict[str, dict] = {}
    for aspect, data in summary.items():
        scores_list = data.pop("scores", [])
        avg = round(sum(scores_list) / len(scores_list), 4) if scores_list else 0.5
        counts = {"positive": data.get("positive",0),
                  "negative": data.get("negative",0),
                  "neutral":  data.get("neutral",0)}
        dominant = max(counts, key=counts.get)
        result[aspect] = {**counts, "avg_score": avg, "dominant": dominant}

    return result
