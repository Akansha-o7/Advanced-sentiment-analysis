import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends
from sqlalchemy.orm import Session

from backend.models.database import get_db, AnalysisSession, RatingData
from backend.services.aggregator import aggregate_reviews
from backend.services.input_handler import resolve_input
from backend.utils.helpers import score_to_grade

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/aggregate", tags=["Aggregation"])

@router.post("/")
def aggregate(  # <-- NO async
    company:     str                  = Form(...),
    location:    Optional[str]        = Form(""),
    review_text: Optional[str]        = Form(None),
    url:         Optional[str]        = Form(None),
    file:        Optional[UploadFile] = File(None),
    db:          Session              = Depends(get_db),
):
    # Read file (synchronous)
    file_bytes = None
    file_name  = None
    if file is not None:
        file_bytes = file.file.read()   # sync
        file_name  = file.filename

    resolved = resolve_input(   # <-- NO await, must be synchronous
        company=company,
        location=location or "",
        review_text=review_text,
        file_bytes=file_bytes,
        file_name=file_name,
        url=url,
    )

    reviews      = resolved["reviews"]
    source_used  = resolved["source_used"]
    entity_type  = resolved["entity_type"]
    suggestions  = resolved["suggestions"]
    warning      = resolved["warning"]

    if not reviews:
        return {
            "company": company,
            "location": location,
            "reviews": [],
            "stats": {"total": 0, "positive": 0, "negative": 0,
                      "neutral": 0, "angry": 0, "avg_score": 0.0,
                      "overall_sentiment": "unknown"},
            "emotion_summary": {}, "aspect_summary": {}, "keywords": [],
            "rating_data": {"available": False},
            "ai_summary": f"No reviews found for '{company}'.",
            "grade": "N/A",
            "sources_used": [],
            "suggestions": suggestions,
            "warning": warning or f"No reviews could be fetched for '{company}'.",
            "entity_type": entity_type,
            "timestamp": datetime.utcnow().isoformat(),
        }

    manual = [r["text"] for r in reviews if r.get("source") in ("manual", "file")]
    scraped = [r for r in reviews if r.get("source") not in ("manual", "file")]

    result = aggregate_reviews(
        company=company,
        location=location or "",
        manual_reviews=manual if manual else None,
        scraped_reviews=scraped if scraped else None,
        entity_type=entity_type,
    )

    stats = result["stats"]
    grade = score_to_grade(stats["avg_score"])

    session_rec = AnalysisSession(
        company=company,
        location=location or "",
        entity_type=entity_type,
        total_reviews=stats["total"],
        avg_score=stats["avg_score"],
        avg_rating=result["rating_data"].get("avg_rating"),
        positive_count=stats["positive"],
        negative_count=stats["negative"],
        neutral_count=stats["neutral"],
        angry_count=stats["angry"],
        sources_used=result["sources_used"],
        emotion_summary=result["emotion_summary"],
        aspect_summary=result["aspect_summary"],
        ai_summary=result["ai_summary"],
        created_at=datetime.utcnow(),
    )
    db.add(session_rec)
    db.flush()

    rd = result.get("rating_data", {})
    if rd.get("available"):
        dist = rd.get("distribution", {})
        db.add(RatingData(
            session_id=session_rec.id,
            company=company,
            avg_rating=rd["avg_rating"],
            total_ratings=rd["total_rated"],
            star_1=dist.get(1, 0),
            star_2=dist.get(2, 0),
            star_3=dist.get(3, 0),
            star_4=dist.get(4, 0),
            star_5=dist.get(5, 0),
            source=source_used,
        ))

    db.commit()
    return {
        **result,
        "grade": grade,
        "session_id": session_rec.id,
        "source_used": source_used,
        "suggestions": suggestions,
        "warning": warning,
    }