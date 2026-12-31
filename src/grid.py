"""Deterministic 9x9 crossword placer. No LLM, no randomness."""

import re
from collections import Counter

SIZE = 9
WORD_COUNT = 8
MAX_NODES = 20_000  # total search budget
PER_START = 2_000  # budget per first-word position
STEP = {"across": (0, 1), "down": (1, 0)}
OTHER = {"across": "down", "down": "across"}


class PlacementError(Exception):
    def __init__(self, code: str, word: str | None, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code, self.word = code, word


def _check(cells: dict, word: str, row: int, col: int, direction: str):
    """Return (crossings, None) if legal, else (0, error_code).
    cells maps (row, col) -> (letter, directions using that cell)."""
    dr, dc = STEP[direction]
    end_row, end_col = row + dr * (len(word) - 1), col + dc * (len(word) - 1)
    if min(row, col) < 0 or max(end_row, end_col) >= SIZE:
        return 0, "GRID_OVERFLOW"
    if (row - dr, col - dc) in cells or (end_row + dr, end_col + dc) in cells:
        return 0, "COLLISION"

    crossings = 0
    for i, letter in enumerate(word):
        r, c = row + dr * i, col + dc * i
        if (r, c) in cells:
            existing, used = cells[r, c]
            if existing != letter or direction in used:
                return 0, "COLLISION"
            crossings += 1
        elif (r + dc, c + dr) in cells or (r - dc, c - dr) in cells:
            return 0, "COLLISION"  # would create an accidental word
    return crossings, None


def _candidates(cells: dict, word: str):
    """All legal crossing positions, plus a tally of why others failed."""
    found, reasons = {}, Counter()
    for (r, c), (letter, used) in cells.items():
        if len(used) > 1:
            continue
        direction = OTHER[next(iter(used))]
        dr, dc = STEP[direction]
        for i, ch in enumerate(word):
            if ch != letter:
                continue
            row, col = r - dr * i, c - dc * i
            crossings, error = _check(cells, word, row, col, direction)
            if error:
                reasons[error] += 1
            else:
                found[row, col, direction] = crossings
    return found, reasons


def _add(cells: dict, word: str, row: int, col: int, direction: str) -> dict:
    new = dict(cells)
    dr, dc = STEP[direction]
    for i, letter in enumerate(word):
        key = (row + dr * i, col + dc * i)
        used = new[key][1] if key in new else frozenset()
        new[key] = (letter, used | {direction})
    return new


def _validate(words: list[str]) -> None:
    if len(words) != WORD_COUNT:
        raise PlacementError(
            "WORD_COUNT", None, f"need {WORD_COUNT} words, got {len(words)}"
        )
    for word in words:
        if not re.fullmatch(r"[A-Z]{3,9}", word):
            raise PlacementError(
                "INVALID_WORD", word, f"'{word}' must be 3-9 letters A-Z"
            )
    for word, n in Counter(words).items():
        if n > 1:
            raise PlacementError("DUPLICATE_WORD", word, f"'{word}' appears {n} times")
    for word in words:
        others = set("".join(w for w in words if w != word))
        if not set(word) & others:
            raise PlacementError(
                "NO_INTERSECTION",
                word,
                f"'{word}' shares no letter with any other word",
            )


def _search(words: list[str]) -> list[tuple]:
    order = sorted(words, key=lambda w: (-len(w), w))
    first = order[0]
    seen, nodes, limit = set(), 0, 0
    best = (0, {}, order)  # deepest partial grid, for diagnostics

    def dfs(cells, placed, remaining):
        nonlocal nodes, best
        if not remaining:
            return placed
        key = frozenset(placed)
        if key in seen or nodes >= limit:
            return None
        seen.add(key)
        nodes += 1
        if len(placed) > best[0]:
            best = (len(placed), cells, remaining)

        options = []
        for word in remaining:
            found, _ = _candidates(cells, word)
            options.append((len(found), word, found))
        # most constrained word first, then positions with most crossings
        for _, word, found in sorted(options, key=lambda o: (o[0], -len(o[1]), o[1])):
            for (row, col, direction), _x in sorted(
                found.items(), key=lambda kv: (-kv[1], kv[0])
            ):
                result = dfs(
                    _add(cells, word, row, col, direction),
                    placed + [(word, row, col, direction)],
                    [w for w in remaining if w != word],
                )
                if result:
                    return result
        return None

    # The first word is always across (down is just the mirror image).
    mid_col = (SIZE - len(first)) / 2
    starts = sorted(
        ((r, c) for r in range(SIZE) for c in range(SIZE - len(first) + 1)),
        key=lambda p: (abs(p[0] - 4) + abs(p[1] - mid_col), p),
    )
    for row, col in starts:
        # cap each start so one bad position can't use the whole budget
        limit = min(MAX_NODES, nodes + PER_START)
        result = dfs(
            _add({}, first, row, col, "across"),
            [(first, row, col, "across")],
            order[1:],
        )
        if result:
            return result
        if nodes >= MAX_NODES:
            break

    depth, cells, remaining = best
    tallies = {w: _candidates(cells, w) for w in remaining}
    word = min(remaining, key=lambda w: (len(tallies[w][0]), -len(w), w))
    reasons = tallies[word][1]
    code = reasons.most_common(1)[0][0] if reasons else "NO_INTERSECTION"
    why = {
        "COLLISION": "every crossing would clash or create accidental letter runs",
        "GRID_OVERFLOW": "every crossing runs past the 9x9 edge",
        "NO_INTERSECTION": "it shares no usable letter with the placed words",
    }[code]
    raise PlacementError(
        code, word, f"could not place '{word}' ({why}); best attempt fit {depth}/8"
    )


def place(words: list[str]) -> dict:
    """Return {'grid': [...], 'words': [...]} or raise PlacementError."""
    _validate(words)
    placed = _search(words)

    cells = {}
    for word, row, col, direction in placed:
        cells = _add(cells, word, row, col, direction)
    grid = [
        "".join(cells.get((r, c), ("#",))[0] for c in range(SIZE)) for r in range(SIZE)
    ]

    starts = sorted({(row, col) for _, row, col, _ in placed})
    number = {pos: n for n, pos in enumerate(starts, 1)}
    entries = [
        {
            "id": f"{number[row, col]}{direction[0].upper()}",
            "direction": direction,
            "row": row + 1,
            "col": col + 1,
            "answer": word,
        }
        for word, row, col, direction in sorted(
            placed, key=lambda p: (p[1], p[2], p[3])
        )
    ]
    return {"grid": grid, "words": entries}
