import argparse
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

API_URL = "https://content.guardianapis.com/search"
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "news"

# Query each group separately so no topic crowds out the others
SECTION_GROUPS = [
    "sport|football",
    "film|music|culture|tv-and-radio",
    "politics|world|business|technology",
    "science|environment",
]
PER_GROUP = 30
MIN_CHARS = 800  # skip stubs and picture captions
MIN_ARTICLES = 20  # don't cache a suspiciously thin day


def _request(params: dict) -> dict:
    for attempt in range(3):
        try:
            resp = requests.get(API_URL, params=params, timeout=30)
        except requests.RequestException as e:
            # the original message contains the URL, and so your API key
            raise RuntimeError(f"Network error: {type(e).__name__}") from None
        if resp.status_code == 429:
            time.sleep(2**attempt)
            continue
        if not resp.ok:
            raise RuntimeError(f"Guardian API returned HTTP {resp.status_code}")
        return resp.json()["response"]
    raise RuntimeError("Guardian API rate limit: try again later")


def fetch_news(news_date: str) -> list[dict]:
    """Return the articles for one day, from cache if present."""
    day = date.fromisoformat(news_date)
    if day >= datetime.now(timezone.utc).date():
        raise ValueError(f"{news_date} is not over yet, pick an earlier date")

    path = CACHE_DIR / f"{news_date}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    load_dotenv()
    key = os.getenv("GUARDIAN_API_KEY")
    if not key:
        raise RuntimeError("GUARDIAN_API_KEY is missing from .env")

    articles, seen = [], set()
    for sections in SECTION_GROUPS:
        data = _request(
            {
                "api-key": key,
                "section": sections,
                "type": "article",
                "from-date": news_date,
                "to-date": news_date,
                "show-fields": "bodyText",
                "order-by": "newest",
                "page-size": PER_GROUP,
            }
        )
        for item in data["results"]:
            url = item["webUrl"]
            published = item["webPublicationDate"][:10]
            content = item.get("fields", {}).get("bodyText", "").strip()
            if url in seen or published != news_date or len(content) < MIN_CHARS:
                continue
            seen.add(url)
            articles.append(
                {
                    "title": item["webTitle"],
                    "url": url,
                    "published_date": published,
                    "content": content,
                    "raw_category": item["sectionId"],
                }
            )
        time.sleep(1)

    if len(articles) < MIN_ARTICLES:
        raise RuntimeError(f"Only {len(articles)} usable articles for {news_date}")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(articles, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return articles


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True, help="YYYY-MM-DD")
    args = parser.parse_args()
    print(f"{len(fetch_news(args.date))} articles ready for {args.date}")
