import logging
import random
from urllib.parse import quote
import requests
from bs4 import BeautifulSoup
from backend.config import MAX_REVIEWS_PER_SOURCE, USER_AGENT

logger = logging.getLogger(__name__)

# Multiple user agents to avoid blocking
USER_AGENTS = [
    USER_AGENT,
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

def _extract_reviews_from_soup(soup):
    """Extract review-like text from BeautifulSoup object."""
    texts = []
    # Try different selectors for search result blocks
    selectors = [
        'li.b_algo',           # Bing classic
        '.b_algo',             # Bing alternative
        'div.b_caption',       # Bing caption container
        'div.g',               # Google result block
        'div[class*="result"]', # Fallback
    ]
    for selector in selectors:
        blocks = soup.select(selector)
        if blocks:
            logger.info(f"Found {len(blocks)} blocks with selector '{selector}'")
            for block in blocks[:MAX_REVIEWS_PER_SOURCE]:
                # Get text from the block (prefer paragraph or caption)
                text_el = block.select_one('p, .b_caption, .VwiC3b, .algo-snippet')
                if not text_el:
                    text_el = block
                text = text_el.get_text(separator=" ", strip=True)
                # Filter short / non-review text
                if 60 < len(text) < 800 and not any(x in text.lower() for x in ['sign in', 'privacy', 'cookie', 'menu']):
                    texts.append(text[:500])
            if texts:
                break
    return texts

def auto_fetch_reviews(name: str) -> dict:
    name = name.strip()
    reviews = []
    headers = {"User-Agent": random.choice(USER_AGENTS), "Accept-Language": "en-US,en;q=0.9"}
    
    # Try Bing first
    for engine in [
        f"https://www.bing.com/search?q={quote(name + ' reviews')}",
        f"https://www.bing.com/search?q={quote(name + ' review')}",
        f"https://www.google.com/search?q={quote(name + ' reviews')}"
    ]:
        try:
            resp = requests.get(engine, headers=headers, timeout=15)
            if resp.status_code != 200:
                logger.warning(f"{engine.split('/')[2]} returned {resp.status_code}")
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            texts = _extract_reviews_from_soup(soup)
            if texts:
                for text in texts:
                    reviews.append({"text": text, "source": engine.split('/')[2], "rating": None})
                logger.info(f"{engine.split('/')[2]}: got {len(texts)} snippets for '{name}'")
                break
            else:
                logger.warning(f"{engine.split('/')[2]}: no snippets found")
        except Exception as e:
            logger.error(f"Failed to fetch from {engine}: {e}")
    
    if not reviews:
        return {
            "reviews": [],
            "entity_type": "company",
            "sources_used": [],
            "warning": f"No reviews found for '{name}'. Try a different name or manual input."
        }
    return {
        "reviews": reviews[:MAX_REVIEWS_PER_SOURCE * 2],
        "entity_type": "company",
        "sources_used": list(set([r["source"] for r in reviews])),
        "suggestions": []
    }