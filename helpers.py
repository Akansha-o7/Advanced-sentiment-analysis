"""
Helper utilities for the sentiment analyzer.
"""

import re
from typing import Optional


def sentiment_emoji(label: str) -> str:
    """Return emoji for sentiment label."""
    emojis = {
        "positive": "😊",
        "negative": "😡",
        "neutral": "😐",
        "angry": "😤"
    }
    return emojis.get(label.lower(), "❓")


def score_to_grade(score: float) -> str:
    """Convert sentiment score to letter grade."""
    if score >= 0.80:
        return "A+"
    elif score >= 0.70:
        return "A"
    elif score >= 0.60:
        return "B"
    elif score >= 0.50:
        return "C"
    elif score >= 0.40:
        return "D"
    else:
        return "F"


def extract_rating_from_text(text: str) -> Optional[float]:
    """Extract star rating from text if present."""
    patterns = [
        r'(\d+(?:\.\d+)?)\s*star',
        r'(\d+(?:\.\d+)?)/5',
        r'rated\s*(\d+(?:\.\d+)?)\s*out of 5',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text.lower())
        if match:
            rating = float(match.group(1))
            if rating <= 5:
                return rating
            elif rating <= 10:
                return rating / 2
    return None


def clean_html(text: str) -> str:
    """Remove HTML tags from text."""
    return re.sub(r'<[^>]+>', '', text)


def truncate_text(text: str, max_length: int = 500) -> str:
    """Truncate text to max length with ellipsis."""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."