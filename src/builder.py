"""Pick 8 words from the pool, place them, swap on failure, validate, save."""

import argparse
import json
import random
import re
from pathlib import Path

from check_puzzle import LIMIT, check
from src.config_manager import load
from src.grid import PlacementError, place
from src.word_pool import build_pool

PUZZLE_DIR = Path(__file__).resolve().parent.parent / "puzzles"
MAX_ATTEMPTS = 300
SWAPS_PER_START = 12  # after this many swaps, pick a fresh set


def _leaks(clue: str, answer: str) -> bool:
    """Same test check_puzzle.py uses, so it also catches hits across word breaks."""
    return answer.lower() in re.sub(r"[^a-z]", "", clue.lower())


def _compatible(entry: dict, chosen: list[dict]) -> bool:
    if _leaks(entry["clue"], entry["word"]):
        return False
    return all(
        entry["word"] != other["word"]
        and not _leaks(
            entry["clue"], other["word"]
        )  # no clue may reveal another answer
        and not _leaks(other["clue"], entry["word"])
        for other in chosen
    )


def _fill(pool, config, keep, banned, rng) -> list[dict] | None:
    """Top up `keep` until every topic quota is met."""
    chosen = list(keep)
    for topic, quota in config.topic_quotas.model_dump().items():
        while sum(e["topic"] == topic for e in chosen) < quota:
            options = [
                e
                for e in pool
                if e["topic"] == topic
                and e["word"] not in banned
                and _compatible(e, chosen)
            ]
            if not options:
                return None
            used_urls = {e["source"]["url"] for e in chosen}
            want_easy = rng.random() < config.headline_hint_balance
            rng.shuffle(options)
            # prefer a new article first, then the wanted headline difficulty
            options.sort(
                key=lambda e: (
                    e["source"]["url"] in used_urls,
                    e["headline_solvable"] != want_easy,
                )
            )
            chosen.append(options[0])
    return chosen


def assemble(pool: list[dict], config, news_date: str, puzzle_id: str):
    """Return (puzzle, list of placement errors). Deterministic for the same inputs."""
    rng = random.Random(f"{news_date}-{config.version}")
    errors, chosen, banned, swaps = [], None, set(), 0

    for _ in range(MAX_ATTEMPTS):
        if chosen is None:
            banned, swaps = set(), 0
            chosen = _fill(pool, config, [], banned, rng)
            if chosen is None:
                continue
        try:
            layout = place([e["word"] for e in chosen])
        except PlacementError as err:
            errors.append(str(err))
            banned.add(err.word)
            swaps += 1
            keep = [e for e in chosen if e["word"] != err.word]
            chosen = (
                None
                if swaps >= SWAPS_PER_START
                else _fill(pool, config, keep, banned, rng)
            )
            continue

        by_word = {e["word"]: e for e in chosen}
        words = [
            slot | {k: by_word[slot["answer"]][k] for k in ("clue", "topic", "source")}
            for slot in layout["words"]
        ]
        puzzle = {
            "puzzle_id": puzzle_id,
            "news_date": news_date,
            "grid": layout["grid"],
            "words": words,
            # placeholders so the checker passes; Chapter 7 replaces them with real plays
            "plays": [
                {"persona": p, "attempts": [], "gave_up": False, "words_solved": 0}
                for p in LIMIT
            ],
        }
        problems = check(puzzle)
        if problems:
            raise RuntimeError(f"Puzzle failed check_puzzle: {problems}")
        return puzzle, errors

    last = errors[-1] if errors else "could not fill the topic quotas from the pool"
    raise RuntimeError(f"No valid puzzle after {MAX_ATTEMPTS} attempts. Last: {last}")


def build_puzzle(news_date: str, version: int, puzzle_id: str) -> Path:
    config = load(version)
    puzzle, errors = assemble(
        build_pool(news_date, version), config, news_date, puzzle_id
    )
    PUZZLE_DIR.mkdir(parents=True, exist_ok=True)
    path = PUZZLE_DIR / f"{puzzle_id}.json"
    path.write_text(json.dumps(puzzle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Built {path} after {len(errors)} failed attempts")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True)
    parser.add_argument("--config", type=int, default=1)
    parser.add_argument("--id", required=True, help="puzzle_id and file name")
    args = parser.parse_args()
    build_puzzle(args.date, args.config, args.id)
