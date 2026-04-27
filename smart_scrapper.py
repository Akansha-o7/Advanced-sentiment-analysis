# # backend/services/smart_scraper.py

# def detect_entity_type(name: str) -> str:
#     name = name.lower()

#     if any(k in name for k in ["iit", "college", "university", "school"]):
#         return "education"

#     if any(k in name for k in ["mall", "restaurant", "cafe", "hotel", "pizza"]):
#         return "local_business"

#     return "company"


# def choose_sources(entity_type: str):
#     if entity_type == "education":
#         return ["career360"]

#     elif entity_type == "local_business":
#         return ["google_places", "mouthshut"]

#     else:
#         return ["trustpilot", "mouthshut"]


# # ── Dummy scrapers (replace later with real scraping) ──

# def scrape_google_places(company, location=None):
#     reviews = [
#         f"{company} has good service",
#         f"{company} location is nice",
#         f"{company} staff behavior is average"
#     ]
#     ratings = [4, 5, 3]
#     return reviews, ratings


# def scrape_trustpilot(company):
#     reviews = [
#         f"{company} is very reliable",
#         f"{company} support is bad",
#         f"{company} experience was okay"
#     ]
#     ratings = [5, 2, 3]
#     return reviews, ratings


# def scrape_mouthshut(company):
#     reviews = [
#         f"{company} quality is poor",
#         f"{company} is worth the money"
#     ]
#     ratings = [2, 4]
#     return reviews, ratings


# def scrape_career360(company):
#     reviews = [
#         f"{company} campus is excellent",
#         f"{company} faculty is average"
#     ]
#     ratings = [5, 3]
#     return reviews, ratings
