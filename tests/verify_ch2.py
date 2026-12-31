import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.labeler import Label, label_news, select

# 1. Offline: filtering logic
fake = [{"url": str(i)} for i in range(3)]
labels = {
    0: Label(id=0, topic="sports", substance=5),
    1: Label(id=1, topic="sports", substance=5, duplicate_of=0),
    2: Label(id=2, topic="other", substance=1),
}
assert [a["url"] for a in select(fake, labels)] == ["0"]

# 2. Live: real labels for one day
articles = label_news(sys.argv[1])
counts = Counter(a["topic"] for a in articles)
print(counts)
for topic in ("sports", "entertainment", "current_affairs"):
    # assert counts[topic] >= 5, f"too few {topic} articles"
    print(f"\n{topic}:")
    for a in [x for x in articles if x["topic"] == topic][:3]:
        print("  -", a["title"])
print("\nPASS")