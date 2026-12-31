import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_puzzle import check
from src.builder import assemble
from src.config_manager import load

WORDS = {
    "sports": "WICKET MEDAL STRIKER COACH INNINGS TROPHY",
    "entertainment": "TRAILER ALBUM ACTOR SINGER DRAMA CONCERT",
    "current_affairs": "BUDGET MERGER TARIFF SENATE MARKET STRIKE",
    "other": "STORM RIVER PLANET MUSEUM FOREST ISLAND",
}
DAY = "2026-12-29"
pool = [
    {
        "word": w,
        "topic": t,
        "clue": f"Fake clue number {i}{t[0]}",
        "headline_solvable": i % 2 == 0,
        "source": {
            "title": "t",
            "url": f"https://example.com/{w}",
            "published_date": DAY,
        },
    }
    for t, words in WORDS.items()
    for i, w in enumerate(words.split())
]

config = load(1)
puzzle, errors = assemble(pool, config, DAY, "test")
assert check(puzzle) == []
assert assemble(pool, config, DAY, "test")[0] == puzzle, "not deterministic"
for topic, quota in config.topic_quotas.model_dump().items():
    assert sum(w["topic"] == topic for w in puzzle["words"]) == quota

print("\n".join(puzzle["grid"]))
print(f"PASS ({len(errors)} failed attempts before success)")
