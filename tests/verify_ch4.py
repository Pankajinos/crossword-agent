import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config_manager import load
from src.word_pool import build_pool, reject_reason

config = load(1)
art = {"title": "Bowler takes late wicket", "content": "The wicket sealed the match."}

# 1. Offline: validation rules
assert reject_reason("WICKET", "It fell late to end things", art, config) is None
assert reject_reason("STUMPS", "Where play ends", art, config) == "not in article"
assert (
    reject_reason("WICKET", "Wickets fell late", art, config)
    == "clue gives away answer"
)

# 2. Live
day = sys.argv[1]
pool = build_pool(day, 1)
words = [p["word"] for p in pool]
assert len(words) == len(set(words)), "duplicate words"
assert all(p["source"]["published_date"] == day for p in pool), "wrong date"

counts = Counter(p["topic"] for p in pool)
for topic, quota in config.topic_quotas.model_dump().items():
    assert counts[topic] >= quota, f"not enough {topic} words"

for p in pool:
    print(f'{p["topic"][:5]:5} {p["word"]:8} {p["clue"]}')
print("\nPASS", dict(counts))
