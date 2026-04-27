# import re

# def detect_entity_type(name: str) -> str:
#     name = name.lower()

#     # Local business keywords
#     if any(k in name for k in ["pizza", "cafe", "restaurant", "mall", "shop", "store"]):
#         return "local"

#     # Colleges
#     if any(k in name for k in ["university", "college", "iit", "school", "institute"]):
#         return "education"

#     # Big companies
#     if any(k in name for k in ["amazon", "flipkart", "tcs", "infosys"]):
#         return "company"

#     return "general"


# def choose_sources(entity_type: str):
#     if entity_type == "local":
#         return ["google_places"]

#     elif entity_type == "company":
#         return ["trustpilot", "mouthshut", "sitejabber"]

#     elif entity_type == "education":
#         return ["career360"]

#     return ["generic"]