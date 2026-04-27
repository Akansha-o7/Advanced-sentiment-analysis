import asyncio
from backend.services.auto_fetch import fetch_generic_web_search

async def main():
    reviews = await fetch_generic_web_search("amazon")
    print(f"Got {len(reviews)} reviews")
    for r in reviews[:2]:
        print(r["text"][:100])
asyncio.run(main())