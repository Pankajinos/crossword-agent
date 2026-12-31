import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "configs"
LOG_PATH = ROOT / "logs" / "improvement_log.json"


class Quotas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sports: int = Field(ge=1, le=3)
    entertainment: int = Field(ge=1, le=3)
    current_affairs: int = Field(ge=1, le=3)
    other: int = Field(ge=0, le=5)

    @model_validator(mode="after")
    def total_is_eight(self):
        total = self.sports + self.entertainment + self.current_affairs + self.other
        if total != 8:
            raise ValueError(f"topic_quotas must sum to 8, got {total}")
        return self


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    parent_version: int | None
    prompt_version: str
    model_name: str
    thinking_level: Literal["minimal", "low", "medium", "high", "xhigh"]
    hint_difficulty: int = Field(ge=1, le=5)
    word_rarity: int = Field(ge=1, le=5)
    word_length_range: tuple[int, int]
    topic_quotas: Quotas
    headline_hint_balance: float = Field(ge=0, le=1)
    clue_max_words: int = Field(ge=5, le=20)
    score: int | None = Field(default=None, ge=0)
    status: Literal["active", "best", "reverted"] = "active"
    changelog: str

    @model_validator(mode="after")
    def valid_length_range(self):
        low, high = self.word_length_range
        if not 3 <= low <= high <= 9:
            raise ValueError("word_length_range must satisfy 3 <= low <= high <= 9")
        return self


def _path(version: int) -> Path:
    return CONFIG_DIR / f"v{version}.json"


def _write(config: Config) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _path(config.version).write_text(config.model_dump_json(indent=2), encoding="utf-8")


def load(version: int) -> Config:
    return Config.model_validate_json(_path(version).read_text(encoding="utf-8"))


def load_all() -> list[Config]:
    versions = sorted(int(p.stem[1:]) for p in CONFIG_DIR.glob("v*.json"))
    return [load(v) for v in versions]


def create_child(parent: Config, changes: dict, changelog: str) -> Config:
    """Save a new version branched from any earlier one."""
    locked = {"version", "parent_version", "score", "status", "changelog"}
    if locked & changes.keys():
        raise ValueError(f"cannot change: {sorted(locked & changes.keys())}")
    data = (
        parent.model_dump()
        | changes
        | {
            "version": max(c.version for c in load_all()) + 1,
            "parent_version": parent.version,
            "score": None,
            "status": "active",
            "changelog": changelog,
        }
    )
    child = Config.model_validate(data)
    _write(child)
    return child


def best_config() -> Config | None:
    """Lowest score wins; on a tie, the newer version."""
    scored = [c for c in load_all() if c.score is not None]
    return min(scored, key=lambda c: (c.score, -c.version), default=None)


def record_score(version: int, score: int) -> Config:
    """Store a result, then mark it best or reverted."""
    previous = best_config()
    config = Config.model_validate(load(version).model_dump() | {"score": score})
    if previous is None or score <= previous.score:
        config.status = "best"
        if previous and previous.version != version:
            previous.status = "active"
            _write(previous)
    else:
        config.status = "reverted"
    _write(config)
    return config


def append_log(entry: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log = json.loads(LOG_PATH.read_text(encoding="utf-8")) if LOG_PATH.exists() else []
    log.append({"logged_at": datetime.now(timezone.utc).isoformat(), **entry})
    LOG_PATH.write_text(json.dumps(log, indent=2), encoding="utf-8")
