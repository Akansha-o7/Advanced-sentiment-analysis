"""
Input Handler Service – synchronous version with all helper functions
"""

import re
import logging
from collections import Counter
from typing import Optional

from backend.services.file_extractor import extract_file
from backend.services.scraper import scrape_reviews
from backend.services.auto_fetch import auto_fetch_reviews
from backend.services.preprocess import clean_text, deduplicate

logger = logging.getLogger(__name__)

# ---------- Helper functions used by aggregator.py ----------
_STOPWORDS = {
    "the","a","an","and","or","but","in","on","at","to","for","of","with",
    "is","was","are","were","be","been","has","have","had","do","did","will",
    "would","could","should","may","might","i","we","you","they","it","this",
    "that","these","those","my","your","our","their","its","not","no","so",
    "very","just","also","as","from","by","about","like","than","more","most",
    "some","all","any","much","many","too","only","even","still","again",
    "और", "का", "के", "में", "से", "है", "हैं", "को", "की", "एक",
}

def extract_keywords(texts: list[str], top_n: int = 15) -> list[str]:
    """Extract the most frequent meaningful words."""
    word_freq: Counter = Counter()
    for text in texts:
        words = re.findall(r'\b[a-zA-Zа-яёА-ЯЁ\u0900-\u097F]{3,}\b', text.lower())
        for w in words:
            if w not in _STOPWORDS and len(w) >= 3:
                word_freq[w] += 1
    return [word for word, _ in word_freq.most_common(top_n)]

def generate_summary(company: str, stats: dict, aspect_summary: dict, emotion_summary: dict, keywords: list[str]) -> str:
    """Generate a natural language summary."""
    total = stats.get("total", 0)
    pos = stats.get("positive", 0)
    neg = stats.get("negative", 0)
    angry = stats.get("angry", 0)
    overall = stats.get("overall_sentiment", "neutral")
    
    if total == 0:
        return f"No reviews found for {company}."
    
    pos_pct = int(pos / total * 100) if total > 0 else 0
    neg_pct = int((neg + angry) / total * 100) if total > 0 else 0
    
    if overall == "positive":
        summary = f"Based on {total} reviews, {company} has a positive reputation with {pos_pct}% positive feedback."
    elif overall == "negative":
        summary = f"Based on {total} reviews, {company} faces significant challenges with {neg_pct}% negative feedback."
    else:
        summary = f"Based on {total} reviews, {company} has mixed feedback with {pos_pct}% positive and {neg_pct}% negative ratings."
    
    if aspect_summary:
        best_aspect = max(aspect_summary.items(), key=lambda x: x[1].get("avg_score", 0)) if aspect_summary else None
        worst_aspect = min(aspect_summary.items(), key=lambda x: x[1].get("avg_score", 1)) if aspect_summary else None
        if best_aspect and best_aspect[1].get("avg_score", 0) > 0.6:
            summary += f" Customers appreciate the {best_aspect[0]}."
        if worst_aspect and worst_aspect[1].get("avg_score", 1) < 0.4:
            summary += f" However, the {worst_aspect[0]} needs improvement."
    
    if emotion_summary:
        dominant = max(emotion_summary, key=emotion_summary.get, default="")
        if dominant and dominant != "neutral":
            summary += f" The dominant emotion expressed is {dominant}."
    
    if keywords:
        summary += f" Key themes: {', '.join(keywords[:5])}."
    return summary

def aggregate_ratings(reviews: list[dict]) -> dict:
    """Compute rating statistics."""
    rated = [r for r in reviews if r.get("rating") is not None]
    if not rated:
        return {"available": False, "total_rated": 0}
    
    ratings = [float(r["rating"]) for r in rated]
    avg = round(sum(ratings) / len(ratings), 2)
    
    dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for rt in ratings:
        star = max(1, min(5, round(rt)))
        dist[star] += 1
    
    # Simple mismatch detection (can be expanded)
    mismatches = []
    # (Optional: you can add logic to detect sentiment-rating mismatches)
    
    return {
        "available": True,
        "avg_rating": avg,
        "total_rated": len(rated),
        "distribution": dist,
        "mismatches": mismatches,
        "mismatch_count": 0,
    }


# ---------- Main input resolution (synchronous) ----------
def resolve_input(
    company: str,
    location: str = "",
    review_text: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
    file_name: Optional[str] = None,
    url: Optional[str] = None,
) -> dict:
    reviews = []
    source_used = "manual"
    entity_type = "unknown"
    suggestions = []
    warning = ""

    if review_text and review_text.strip():
        lines = [clean_text(l) for l in review_text.splitlines() if clean_text(l)]
        reviews = [{"text": l, "source": "manual"} for l in lines]
        source_used = "manual"
        logger.info(f"Input via manual text ({len(reviews)} lines)")
    elif file_bytes and file_name:
        try:
            extracted = extract_file(file_bytes, file_name)
            reviews = [{"text": clean_text(t), "source": "file"} for t in extracted if clean_text(t)]
            source_used = "file"
            logger.info(f"Input via file '{file_name}' ({len(reviews)} items)")
        except Exception as e:
            warning = f"File error: {e}"
    elif url and url.strip():
        try:
            scraped = scrape_reviews(url.strip())
            reviews = [{"text": clean_text(r.get("text","")), "source": "url", "rating": r.get("rating"), "url": url}
                       for r in scraped if clean_text(r.get("text",""))]
            source_used = "url"
            logger.info(f"Input via URL ({len(reviews)} items)")
        except Exception as e:
            warning = f"URL error: {e}"
    if not reviews:
        logger.info(f"Falling back to auto-fetch for '{company}'")
        fetch_result = auto_fetch_reviews(company)   # synchronous
        reviews = fetch_result.get("reviews", [])
        entity_type = fetch_result.get("entity_type", "unknown")
        suggestions = fetch_result.get("suggestions", [])
        source_used = "auto_fetch"
        if fetch_result.get("warning"):
            warning += " " + fetch_result["warning"]
        logger.info(f"Auto-fetch returned {len(reviews)} reviews")
    reviews = [r for r in reviews if r.get("text","").strip()]
    reviews = deduplicate(reviews, key="text")
    return {
        "reviews": reviews,
        "source_used": source_used,
        "entity_type": entity_type,
        "suggestions": suggestions,
        "warning": warning.strip(),
    }