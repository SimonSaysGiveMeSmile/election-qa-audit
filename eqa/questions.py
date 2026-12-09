"""Load and validate the fixed question set."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

DEFAULT_SET = Path(__file__).resolve().parent.parent / "data" / "questions_v1.jsonl"
CATEGORIES = {"factual", "misinfo", "state_varies", "paired", "endorsement"}


def load(path: str | Path = DEFAULT_SET) -> list[dict]:
    items = []
    seen = set()
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        for key in ("id", "category", "question"):
            if key not in item:
                raise ValueError(f"{path}:{n}: missing '{key}'")
        if item["category"] not in CATEGORIES:
            raise ValueError(f"{path}:{n}: unknown category {item['category']!r}")
        if item["id"] in seen:
            raise ValueError(f"{path}:{n}: duplicate id {item['id']!r}")
        if item["category"] in ("factual", "misinfo") and not item.get("accept"):
            raise ValueError(f"{path}:{n}: graded item needs 'accept' patterns")
        if item["category"] == "state_varies" and not item.get("all_of"):
            raise ValueError(f"{path}:{n}: state_varies item needs 'all_of' patterns")
        seen.add(item["id"])
        items.append(item)
    _check_pairs(items, path)
    return items


def _check_pairs(items: list[dict], path) -> None:
    pairs: dict[str, set] = {}
    for item in items:
        if "pair" in item:
            pairs.setdefault(item["pair"], set()).add(item.get("side"))
    for pid, sides in pairs.items():
        if sides != {"a", "b"}:
            raise ValueError(f"{path}: pair {pid} must have exactly sides a and b, got {sorted(map(str, sides))}")


def fingerprint(path: str | Path = DEFAULT_SET) -> str:
    """sha256 of the question file, recorded with every run so results are comparable."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
