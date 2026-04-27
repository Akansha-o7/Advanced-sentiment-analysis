"""
/analyze route – single review or batch sentiment analysis.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from backend.models.database import get_db, SentimentResult
from backend.services.sentiment import analyze_hybrid
from backend.services.preprocess import clean_text, detect_language, translate_to_english
from backend.utils.helpers import sentiment_emoji, score_to_grade

router = APIRouter(prefix="/analyze", tags=["Analysis"])


# ── Pydantic Schemas ───────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    text:    str         = Field(..., min_length=2, description="Review text to analyze")
    company: str         = Field(default="Unknown", description="Company name")
    source:  str         = Field(default="manual")
    save:    bool        = Field(default=True, description="Persist result to DB")


class BatchAnalyzeRequest(BaseModel):
    reviews: list[str]  = Field(..., description="List of review strings")
    company: str        = Field(default="Unknown")
    source:  str        = Field(default="manual")


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/")
async def analyze_review(req: AnalyzeRequest, db: Session = Depends(get_db)):
    """Analyze sentiment of a single review."""
    text = clean_text(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Review text cannot be empty after cleaning.")

    lang     = detect_language(text)
    text_en  = translate_to_english(text, lang) if lang != "en" else text
    result   = analyze_hybrid(text_en)

    # Persist to DB if requested
    record = None
    if req.save:
        record = SentimentResult(
            review_id      = 0,   # standalone, no parent review
            company        = req.company,
            review_text    = text,
            vader_compound = result["vader"]["compound"],
            vader_label    = result["vader"]["label"],
            bert_label     = result["bert"]["label"],
            bert_score     = result["bert"]["score"],
            final_label    = result["final_label"],
            final_score    = result["final_score"],
            source         = req.source,
            language       = lang,
            created_at     = datetime.utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return {
        "company":     req.company,
        "text":        text,
        "language":    lang,
        "vader":       result["vader"],
        "bert":        result["bert"],
        "final_label": result["final_label"],
        "final_score": result["final_score"],
        "emoji":       sentiment_emoji(result["final_label"]),
        "grade":       score_to_grade(result["final_score"]),
        "db_id":       record.id if record else None,
    }


@router.post("/batch")
async def analyze_batch(req: BatchAnalyzeRequest, db: Session = Depends(get_db)):
    """Analyze a list of review strings and return aggregate stats."""
    if not req.reviews:
        raise HTTPException(status_code=400, detail="No reviews provided.")

    results     = []
    label_count = {"positive": 0, "negative": 0, "neutral": 0, "angry": 0}
    score_total = 0.0

    for raw in req.reviews:
        text    = clean_text(raw)
        if not text:
            continue
        lang    = detect_language(text)
        text_en = translate_to_english(text, lang) if lang != "en" else text
        result  = analyze_hybrid(text_en)

        label = result["final_label"]
        label_count[label] = label_count.get(label, 0) + 1
        score_total += result["final_score"]

        record = SentimentResult(
            company        = req.company,
            review_text    = text,
            vader_compound = result["vader"]["compound"],
            vader_label    = result["vader"]["label"],
            bert_label     = result["bert"]["label"],
            bert_score     = result["bert"]["score"],
            final_label    = label,
            final_score    = result["final_score"],
            source         = req.source,
            language       = lang,
        )
        db.add(record)
        results.append({
            "text":        text,
            "language":    lang,
            "final_label": label,
            "final_score": result["final_score"],
            "emoji":       sentiment_emoji(label),
        })

    db.commit()

    n = len(results) or 1
    return {
        "company":      req.company,
        "total":        len(results),
        "results":      results,
        "label_counts": label_count,
        "avg_score":    round(score_total / n, 4),
    }


@router.get("/history/{company}")
async def get_history(company: str, limit: int = 50, db: Session = Depends(get_db)):
    """Fetch recent sentiment results for a company."""
    rows = (
        db.query(SentimentResult)
        .filter(SentimentResult.company == company)
        .order_by(SentimentResult.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id":          r.id,
            "text":        r.review_text,
            "final_label": r.final_label,
            "final_score": r.final_score,
            "source":      r.source,
            "language":    r.language,
            "created_at":  r.created_at.isoformat(),
        }
        for r in rows
    ]
