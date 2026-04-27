"""
SQLAlchemy ORM models – v2.0.
New tables: EmotionResult, AspectSentiment, RatingData
Updated: SentimentResult gains emotion + aspect JSON columns.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text,
    DateTime, create_engine, JSON, Boolean
)
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Review(Base):
    """Raw review record from any source."""
    __tablename__ = "reviews"

    id         = Column(Integer, primary_key=True, index=True)
    company    = Column(String(255), index=True, nullable=False)
    location   = Column(String(255), default="")
    source     = Column(String(100), default="manual")
    text       = Column(Text, nullable=False)
    rating     = Column(Float, nullable=True)        # star rating 1-5 if available
    language   = Column(String(20), default="en")
    created_at = Column(DateTime, default=datetime.utcnow)


class SentimentResult(Base):
    """Sentiment + emotion + aspect result for one review."""
    __tablename__ = "sentiment_results"

    id              = Column(Integer, primary_key=True, index=True)
    review_id       = Column(Integer, index=True, default=0)
    company         = Column(String(255), index=True)
    location        = Column(String(255), default="")
    review_text     = Column(Text)
    rating          = Column(Float, nullable=True)

    # Sentiment
    vader_compound  = Column(Float, default=0.0)
    vader_label     = Column(String(20), default="neutral")
    bert_label      = Column(String(20), default="neutral")
    bert_score      = Column(Float, default=0.0)
    final_label     = Column(String(20), default="neutral")
    final_score     = Column(Float, default=0.0)

    # Emotion (JSON: {"joy": 0.8, "anger": 0.1, ...})
    emotions        = Column(JSON, default=dict)
    dominant_emotion= Column(String(30), default="neutral")

    # Aspect sentiment (JSON: {"food": "positive", "service": "negative", ...})
    aspects         = Column(JSON, default=dict)

    # Keywords (JSON list)
    keywords        = Column(JSON, default=list)

    source          = Column(String(100), default="manual")
    language        = Column(String(20), default="en")
    extra           = Column(JSON, default=dict)
    created_at      = Column(DateTime, default=datetime.utcnow)


class AnalysisSession(Base):
    """Tracks a full multi-source analysis run."""
    __tablename__ = "analysis_sessions"

    id              = Column(Integer, primary_key=True, index=True)
    company         = Column(String(255))
    location        = Column(String(255), default="")
    entity_type     = Column(String(50), default="unknown")   # brand|local|college|restaurant
    total_reviews   = Column(Integer, default=0)
    avg_score       = Column(Float, default=0.0)
    avg_rating      = Column(Float, nullable=True)
    positive_count  = Column(Integer, default=0)
    negative_count  = Column(Integer, default=0)
    neutral_count   = Column(Integer, default=0)
    angry_count     = Column(Integer, default=0)
    sources_used    = Column(JSON, default=list)
    emotion_summary = Column(JSON, default=dict)
    aspect_summary  = Column(JSON, default=dict)
    ai_summary      = Column(Text, default="")
    created_at      = Column(DateTime, default=datetime.utcnow)


class RatingData(Base):
    """Aggregated star-rating data for a session."""
    __tablename__ = "rating_data"

    id              = Column(Integer, primary_key=True, index=True)
    session_id      = Column(Integer, index=True)
    company         = Column(String(255), index=True)
    avg_rating      = Column(Float, default=0.0)
    total_ratings   = Column(Integer, default=0)
    star_1          = Column(Integer, default=0)
    star_2          = Column(Integer, default=0)
    star_3          = Column(Integer, default=0)
    star_4          = Column(Integer, default=0)
    star_5          = Column(Integer, default=0)
    source          = Column(String(100), default="unknown")
    created_at      = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
