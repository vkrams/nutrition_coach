"""
Meal logger.

This is the one piece of the pipeline that is NOT a Mistral agent on
purpose -- recording a meal, its calorie count, and a timestamp is a
deterministic bookkeeping task, so it's just a small local JSON Lines
file. Keeping it separate from the AI agents also means your meal history
survives even if the Mistral API is completely unavailable.
"""

import json
import uuid
from datetime import datetime, timezone

import config


def log_meal(entry: dict) -> dict:
    """
    Append a meal entry to the log file. `entry` should already contain the
    meal text, calories, preference, goal, suggestion, etc. This function
    adds an id and a timestamp and writes the record.

    Returns the full stored record (including id/timestamp).
    """
    record = {
        "id": uuid.uuid4().hex[:8],
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **entry,
    }
    with config.MEAL_LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


def read_all_logs() -> list:
    """Return all logged meals, most recent first."""
    if not config.MEAL_LOG_FILE.exists():
        return []

    records = []
    with config.MEAL_LOG_FILE.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    records.reverse()
    return records


def compute_stats(records: list) -> dict:
    """Small summary stats shown at the top of the history page."""
    if not records:
        return {"total_meals": 0, "total_calories": 0, "average_calories": 0}

    total_calories = sum(int(r.get("calories", 0)) for r in records)
    return {
        "total_meals": len(records),
        "total_calories": total_calories,
        "average_calories": round(total_calories / len(records)),
    }
