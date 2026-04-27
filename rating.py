# from collections import Counter

# def analyze_ratings(ratings):
#     if not ratings:
#         return {}

#     count = Counter(str(r) for r in ratings)

#     avg = sum(ratings) / len(ratings)

#     return {
#         "1": count.get("1", 0),
#         "2": count.get("2", 0),
#         "3": count.get("3", 0),
#         "4": count.get("4", 0),
#         "5": count.get("5", 0),
#         "avg_rating": round(avg, 2)
#     }