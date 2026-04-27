"""
Web scraping service with improved selectors.
"""

import time
import logging
import re
from urllib.parse import urlparse, quote_plus

import requests
from bs4 import BeautifulSoup

from backend.config import (
    SCRAPE_DELAY_SECONDS,
    MAX_REVIEWS_PER_SOURCE,
    REQUEST_TIMEOUT,
    USER_AGENT,
)

logger = logging.getLogger(__name__)


def scrape_trustpilot(company_slug: str) -> list[dict]:
    """
    Scrape Trustpilot reviews for a company.
    company_slug: e.g. 'amazon.com' or a full URL
    """
    # Extract slug from URL if needed
    if "trustpilot.com" in company_slug:
        if "/review/" in company_slug:
            company_slug = company_slug.split("/review/")[-1].split("/")[0]
        else:
            # Try to extract from search
            company_slug = company_slug.split("query=")[-1].split("&")[0] if "query=" in company_slug else company_slug
    
    url = f"https://www.trustpilot.com/review/{company_slug}"
    time.sleep(SCRAPE_DELAY_SECONDS)
    
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    
    reviews = []
    
    try:
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # Trustpilot review selectors
        review_cards = soup.find_all("article", {"data-service-review-card-paper": "true"})
        
        if not review_cards:
            # Alternative selectors
            review_cards = soup.find_all("div", class_=re.compile(r"review-card|paper-card"))
        
        for card in review_cards[:MAX_REVIEWS_PER_SOURCE]:
            # Get review text
            text = None
            for selector in [
                ("p", {"data-service-review-text-typography": "true"}),
                ("p", {"class_": re.compile(r"typography_body")}),
                ("div", {"class_": re.compile(r"review-content|review-text")}),
            ]:
                if isinstance(selector[1], dict):
                    el = card.find(selector[0], selector[1])
                else:
                    el = card.find(selector[0], class_=selector[1])
                if el:
                    text = el.get_text(strip=True)
                    break
            
            if not text:
                # Fallback: get all paragraphs
                paragraphs = card.find_all("p")
                text = " ".join([p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20])
            
            if text and len(text) > 30:
                # Get rating
                rating = None
                star_el = card.find("div", class_=re.compile(r"star-rating"))
                if star_el:
                    rating_text = star_el.get("aria-label", "")
                    rating_match = re.search(r'(\d+)', rating_text)
                    if rating_match:
                        rating = int(rating_match.group(1))
                
                reviews.append({
                    "text": text[:2000],
                    "source": "trustpilot",
                    "rating": rating,
                })
                
                if len(reviews) >= MAX_REVIEWS_PER_SOURCE:
                    break
        
        logger.info(f"Trustpilot: scraped {len(reviews)} reviews from {company_slug}")
        
    except Exception as e:
        logger.warning(f"Trustpilot scrape failed for {company_slug}: {e}")
    
    return reviews


def scrape_reviews(url: str) -> list[dict]:
    """
    Scrape reviews from any URL.
    """
    time.sleep(SCRAPE_DELAY_SECONDS)
    reviews = []
    
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    
    try:
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Review text selectors (common patterns)
        selectors = [
            ("div", {"class_": re.compile(r'review.*text|comment.*text|feedback.*text', re.I)}),
            ("p", {"class_": re.compile(r'review.*text|comment.*text', re.I)}),
            ("div", {"itemprop": "reviewBody"}),
            ("div", {"class_": re.compile(r'review.*content|comment.*content', re.I)}),
            ("blockquote", {}),
            ("div", {"class_": "review-card"}),
            ("div", {"data-testid": "review-card"}),
        ]
        
        found_reviews = []
        for tag, attrs in selectors:
            if "class_" in attrs:
                found_reviews = soup.find_all(tag, class_=attrs["class_"])
            elif attrs:
                found_reviews = soup.find_all(tag, attrs=attrs)
            else:
                found_reviews = soup.find_all(tag)
            
            if found_reviews:
                break
        
        # If no specific reviews found, look for substantial paragraphs
        if not found_reviews:
            paragraphs = soup.find_all("p")
            for p in paragraphs:
                text = p.get_text(strip=True)
                if 50 < len(text) < 1500:
                    reviews.append({
                        "text": text,
                        "source": "url",
                        "url": url,
                    })
                    if len(reviews) >= MAX_REVIEWS_PER_SOURCE:
                        break
        
        # Process found reviews
        for el in found_reviews[:MAX_REVIEWS_PER_SOURCE]:
            text = el.get_text(separator=" ", strip=True)
            # Clean up text
            text = re.sub(r'\s+', ' ', text)
            if 40 < len(text) < 3000:
                reviews.append({
                    "text": text[:2000],
                    "source": "url",
                    "url": url,
                })
        
        logger.info(f"Scraped {len(reviews)} reviews from {url}")
        
    except Exception as e:
        logger.error(f"Scraping failed for {url}: {e}")
    
    return reviews