"""
Aggregator Service  (v2.0)
===========================
Merges reviews from all sources, runs full NLP pipeline:
  - Sentiment (VADER + BERT hybrid)
  - Emotion detection
  - Aspect-based sentiment
  - Keyword extraction
  - Rating aggregation
  - AI summary generation
"""

import logging
from collections import Counter
from datetime import datetime
from typing import Optional

from backend.services.preprocess   import deduplicate, detect_language, translate_to_english, clean_text
from backend.services.sentiment    import analyze_hybrid
from backend.services.emotion      import detect_emotions, batch_detect_emotions
from backend.services.aspect_sentiment import detect_aspects, summarise_aspects
from backend.services.input_handler import extract_keywords, generate_summary, aggregate_ratings

logger = logging.getLogger(__name__)


# ── Core Aggregation ──────────────────────────────────────────────────────────

def aggregate_reviews(
    company:         str,
    location:        str             = "",
    manual_reviews:  Optional[list[str]]   = None,
    scraped_reviews: Optional[list[dict]]  = None,
    csv_reviews:     Optional[list[str]]   = None,
    api_reviews:     Optional[list[dict]]  = None,
    entity_type:     str             = "unknown",
) -> dict:
    """
    Full aggregation pipeline.
    Returns comprehensive result dict with sentiment, emotions, aspects,
    keywords, rating data, and an AI summary.
    """
    all_reviews: list[dict] = []

    # Normalise all input sources into {text, source} dicts
    def _add(texts, source):
        for t in (texts or []):
            t = clean_text(str(t))
            if t:
                all_reviews.append({"text": t, "source": source})

    def _add_dicts(dicts, source):
        for d in (dicts or []):
            t = clean_text(d.get("text", ""))
            if t:
                entry = {"text": t, "source": d.get("source", source)}
                for k in ("url", "rating", "author", "date", "place", "address"):
                    if k in d and d[k] is not None:
                        entry[k] = d[k]
                all_reviews.append(entry)

    _add(manual_reviews, "manual")
    _add(csv_reviews,    "file")
    _add_dicts(scraped_reviews, "url")
    _add_dicts(api_reviews,     "api")

    if not all_reviews:
        logger.warning("Aggregator: no reviews for '%s'", company)
        return _empty_result(company, location)

    # ── Deduplication ────────────────────────────────────────────────────────
    unique = deduplicate(all_reviews, key="text")
    logger.info("Aggregator: %d → %d after dedup", len(all_reviews), len(unique))

    # ── Language detection + translation ─────────────────────────────────────
    for r in unique:
        lang = detect_language(r["text"])
        r["language"] = lang
        r["text_en"]  = translate_to_english(r["text"], lang) if lang != "en" else r["text"]

    # ── Sentiment analysis ────────────────────────────────────────────────────
    for r in unique:
        result = analyze_hybrid(r.get("text_en", r["text"]))
        r["sentiment"]   = result
        r["final_label"] = result["final_label"]
        r["final_score"] = result["final_score"]

    # ── Emotion detection ─────────────────────────────────────────────────────
    batch_detect_emotions(unique, text_key="text_en")

    # ── Aspect-based sentiment ────────────────────────────────────────────────
    for r in unique:
        r["aspects"] = detect_aspects(r.get("text_en", r["text"]))

    # ── Aggregate stats ───────────────────────────────────────────────────────
    label_counts = Counter(r["final_label"] for r in unique)
    scores       = [r["final_score"] for r in unique]
    avg_score    = sum(scores) / len(scores) if scores else 0.0
    sources_used = list({r["source"] for r in unique})

    overall = ("positive" if avg_score >= 0.65
               else "negative" if avg_score <= 0.35
               else "neutral")

    stats = {
        "total":             len(unique),
        "positive":          label_counts.get("positive", 0),
        "negative":          label_counts.get("negative", 0),
        "neutral":           label_counts.get("neutral",  0),
        "angry":             label_counts.get("angry",    0),
        "avg_score":         round(avg_score, 4),
        "overall_sentiment": overall,
        "sources_used":      sources_used,
    }

    # ── Emotion summary ───────────────────────────────────────────────────────
    emotion_totals: dict[str, float] = {}
    for r in unique:
        emo = r.get("emotions", {})
        for e, s in emo.get("scores", {}).items():
            emotion_totals[e] = emotion_totals.get(e, 0) + s
    n = max(len(unique), 1)
    emotion_summary = {e: round(v / n, 4) for e, v in emotion_totals.items()}

    # ── Aspect summary ────────────────────────────────────────────────────────
    aspect_summary = summarise_aspects(unique)

    # ── Keywords ─────────────────────────────────────────────────────────────
    keywords = extract_keywords([r.get("text_en", r["text"]) for r in unique], top_n=15)

    # ── Rating data ───────────────────────────────────────────────────────────
    rating_data = aggregate_ratings(unique)

    # ── AI summary ────────────────────────────────────────────────────────────
    ai_summary = generate_summary(company, stats, aspect_summary, emotion_summary, keywords)

    return {
        "company":        company,
        "location":       location,
        "entity_type":    entity_type,
        "reviews":        unique,
        "stats":          stats,
        "emotion_summary":emotion_summary,
        "aspect_summary": aspect_summary,
        "keywords":       keywords,
        "rating_data":    rating_data,
        "ai_summary":     ai_summary,
        "sources_used":   sources_used,
        "timestamp":      datetime.utcnow().isoformat(),
    }


def _empty_result(company, location=""):
    return {
        "company":        company,
        "location":       location,
        "entity_type":    "unknown",
        "reviews":        [],
        "stats": {
            "total": 0, "positive": 0, "negative": 0,
            "neutral": 0, "angry": 0, "avg_score": 0.0,
            "overall_sentiment": "unknown", "sources_used": [],
        },
        "emotion_summary": {},
        "aspect_summary":  {},
        "keywords":        [],
        "rating_data":     {"available": False},
        "ai_summary":      "No reviews found to analyze.",
        "sources_used":    [],
        "timestamp":       datetime.utcnow().isoformat(),
    }


def filter_by_sentiment(reviews, label):
    if label.lower() == "all":
        return reviews
    return [r for r in reviews if r.get("final_label") == label.lower()]
