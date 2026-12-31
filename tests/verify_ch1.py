import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.news import CACHE_DIR, fetch_news

day = sys.argv[1]
first = fetch_news(day)
assert (CACHE_DIR / f"{day}.json").exists(), "cache file missing"
assert fetch_news(day) == first, "cache read differs from fetch"

required = {"title", "url", "published_date", "content", "raw_category"}
for a in first:
    assert required <= a.keys(), f"missing fields: {a.get('url')}"
    assert a["published_date"] == day, f"wrong date: {a['url']}"
    assert a["content"], f"empty content: {a['url']}"
assert len({a["url"] for a in first}) == len(first), "duplicate URLs"

print(f"PASS: {len(first)} articles")
print(Counter(a["raw_category"] for a in first))