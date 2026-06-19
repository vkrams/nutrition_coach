"""
Calorie estimation agent.

Primary path: a Mistral agent equipped with the built-in `web_search` tool
looks up calorie information for the meal the user typed in and reports
back a structured estimate.

Fallback path: if the Mistral API isn't configured, the call fails, or the
response can't be parsed, we fall back to agents/food_db.py -- a small
local keyword-based calorie table -- so the app always returns *something*
useful.
"""

import logging
import re

import config
import mistral_helpers
from agents import food_db

logger = logging.getLogger("nutrition_coach.calorie_agent")

CACHE_KEY = "calorie_agent"

INSTRUCTIONS = """You are a precise nutrition calorie estimator.

Given a short description of a meal a user just ate, use web search to find
a reasonable calorie estimate for that meal (per the portion described, or
a typical single serving if no portion is given).

You MUST reply using exactly this format and nothing else:

CALORIES: <a single integer, your best estimate>
NOTES: <one or two short sentences explaining how you arrived at the number, e.g. what you searched for or what serving size you assumed>

Do not add any extra commentary, headings, or formatting outside those two lines.
"""

_CALORIES_RE = re.compile(r"CALORIES:\s*([\d,]+)", re.IGNORECASE)
_NOTES_RE = re.compile(r"NOTES:\s*(.+)", re.IGNORECASE | re.DOTALL)


def _build_agent(client):
    return client.beta.agents.create(
        model=config.MISTRAL_MODEL,
        name="Calorie Web Search Agent",
        description="Estimates meal calories using the built-in web_search tool.",
        instructions=INSTRUCTIONS,
        tools=[{"type": "web_search"}],
        completion_args={"temperature": 0.2, "top_p": 0.9},
    )


def _parse_response_text(text: str) -> dict:
    calories_match = _CALORIES_RE.search(text)
    notes_match = _NOTES_RE.search(text)

    if not calories_match:
        raise ValueError(f"Could not find a CALORIES line in agent response: {text!r}")

    calories = int(calories_match.group(1).replace(",", ""))
    notes = notes_match.group(1).strip() if notes_match else ""
    return {"calories": calories, "notes": notes}


def _estimate_via_web_search(meal_text: str) -> dict:
    client = mistral_helpers.get_client()
    agent_id = mistral_helpers.get_or_create_agent(CACHE_KEY, _build_agent)

    response = client.beta.conversations.start(
        agent_id=agent_id,
        inputs=f"Meal: {meal_text}",
    )
    text = mistral_helpers.extract_text(response)
    parsed = _parse_response_text(text)
    parsed["source"] = "web_search"
    parsed["tool"] = "Mistral Agents API \u2014 web_search"
    return parsed


def estimate_calories(meal_text: str) -> dict:
    """
    Estimate calories for `meal_text`.

    Always returns a dict with: calories (int), notes (str), source
    ("web_search" or "fallback"), tool (human-readable description of what
    actually ran).
    """
    if config.MISTRAL_ENABLED:
        try:
            return _estimate_via_web_search(meal_text)
        except Exception as exc:  # noqa: BLE001 - we deliberately fall back on *any* failure
            logger.warning("Web search calorie estimate failed, falling back: %s", exc)

    result = food_db.estimate(meal_text)
    return {
        "calories": result["calories"],
        "notes": result["notes"],
        "source": "fallback",
        "tool": "Local fallback estimator (keyword match)",
    }
