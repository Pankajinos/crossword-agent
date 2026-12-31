import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.grid import PlacementError, place


def runs(lines):
    """Every horizontal and vertical run of 2+ letters."""
    found = set()
    for direction, rows in (
        ("across", lines),
        ("down", ["".join(x) for x in zip(*lines)]),
    ):
        for i, line in enumerate(rows):
            start = 0
            for part in line.split("#"):
                if len(part) > 1:
                    r, c = (i, start) if direction == "across" else (start, i)
                    found.add((part, r + 1, c + 1, direction))
                start += len(part) + 1
    return found


def connected(lines):
    cells = {(r, c) for r in range(9) for c in range(9) if lines[r][c] != "#"}
    stack, seen = [min(cells)], set()
    while stack:
        r, c = stack.pop()
        if (r, c) in cells and (r, c) not in seen:
            seen.add((r, c))
            stack += [(r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)]
    return seen == cells


WORDS = ["TRAILER", "WICKET", "ALBUM", "BUDGET", "MEDAL", "MERGER", "ACTOR", "SINGER"]
result = place(WORDS)
grid = result["grid"]
assert len(grid) == 9 and all(len(row) == 9 for row in grid)
listed = {(w["answer"], w["row"], w["col"], w["direction"]) for w in result["words"]}
assert runs(grid) == listed, "grid has missing or accidental words"
assert connected(grid), "not connected"
assert place(WORDS) == result, "not deterministic"
assert place(WORDS[::-1]) == result, "depends on input order"

for bad, code in [
    (WORDS[:7], "WORD_COUNT"),
    (WORDS[:7] + ["ZZZ"], "NO_INTERSECTION"),
    (WORDS[:7] + ["ACTOR"], "DUPLICATE_WORD"),
]:
    try:
        place(bad)
        raise AssertionError(f"expected {code}")
    except PlacementError as e:
        assert e.code == code, e
        print(e)

print("\n".join(grid))
print("PASS")
