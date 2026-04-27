"""
/scrape route – trigger web scraping and optionally run sentiment analysis.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from backend.services.scraper import scrape_reviews, scrape_trustpilot
from backend.services.sentiment import analyze_hybrid
from backend.services.preprocess import detect_language, translate_to_english, clean_text
from backend.utils.helpers import sentiment_emoji

router = APIRouter(prefix="/scrape", tags=["Scraping"])


class ScrapeRequest(BaseModel):
    url:         str  = Field(..., description="URL to scrape reviews from")
    company:     str  = Field(default="Unknown")
    analyze:     bool = Field(default=True,  description="Run sentiment on scraped reviews")
    trustpilot:  bool = Field(default=False, description="Treat URL as a Trustpilot company slug")


@router.post("/")
async def scrape(req: ScrapeRequest):
    """
    Scrape reviews from a URL.
    If analyze=True, each review is passed through the sentiment pipeline.
    """
    if req.trustpilot:
        # Extract slug from URL or use raw value
        if "trustpilot.com" in req.url:
            slug = req.url.split("trustpilot.com/review/")[-1].strip("/")
        else:
            slug = req.url
        reviews = scrape_trustpilot(slug)
    else:
        reviews = scrape_reviews(req.url)

    if not reviews:
        return {
            "company": req.company,
            "url":     req.url,
            "scraped": 0,
            "reviews": [],
            "message": "No reviews found. The site may require JS rendering or block bots.",
        }

    # Language detection + translation
    for r in reviews:
        text = clean_text(r.get("text", ""))
        lang = detect_language(text)
        r["language"] = lang
        r["text_en"]  = translate_to_english(text, lang) if lang != "en" else text

    if req.analyze:
        for r in reviews:
            result = analyze_hybrid(r.get("text_en", r["text"]))
            r["final_label"] = result["final_label"]
            r["final_score"] = result["final_score"]
            r["emoji"]       = sentiment_emoji(result["final_label"])

    return {
        "company": req.company,
        "url":     req.url,
        "scraped": len(reviews),
        "reviews": reviews,
    }