"""
Meal suggestion agent.

Primary path: a plain Mistral agent (no tools needed) reasons over what the
user just ate, their stated dietary preference and goal, and suggests a
healthy follow-up meal with a short description and a simple recipe.

Fallback path: if Mistral isn't configured or the call fails, a small
rule-based generator picks one of a few template suggestions based on the
calorie estimate and dietary preference.
"""

import logging
import re

import config
import mistral_helpers

logger = logging.getLogger("nutrition_coach.suggestion_agent")

CACHE_KEY = "suggestion_agent"

INSTRUCTIONS = """You are a friendly, practical nutrition coach.

The user will tell you about a meal they just ate (with an estimated
calorie count), their dietary preference, and their health goal. Suggest
ONE healthy meal they could eat next that balances out their day and fits
their preference and goal.

You MUST reply using exactly this format and nothing else:

MEAL_NAME: <a short, appetizing name for the dish>
DESCRIPTION: <one or two sentences describing the dish and why it's a good follow-up choice>
RECIPE: <3 to 5 short steps separated by " | ", e.g. "Step one | Step two | Step three">

Do not add any extra commentary, headings, or formatting outside those three lines.
"""

_NAME_RE = re.compile(r"MEAL_NAME:\s*(.+)")
_DESC_RE = re.compile(r"DESCRIPTION:\s*(.+)")
_RECIPE_RE = re.compile(r"RECIPE:\s*(.+)", re.DOTALL)


def _build_agent(client):
    return client.beta.agents.create(
        model=config.MISTRAL_MODEL,
        name="Nutrition Suggestion Agent",
        description="Suggests a healthy follow-up meal based on what the user just ate.",
        instructions=INSTRUCTIONS,
        completion_args={"temperature": 0.6, "top_p": 0.95},
    )


def _parse_response_text(text: str) -> dict:
    name_match = _NAME_RE.search(text)
    desc_match = _DESC_RE.search(text)
    recipe_match = _RECIPE_RE.search(text)

    if not name_match:
        raise ValueError(f"Could not find a MEAL_NAME line in agent response: {text!r}")

    recipe_steps = []
    if recipe_match:
        recipe_steps = [s.strip() for s in recipe_match.group(1).split("|") if s.strip()]

    return {
        "meal_name": name_match.group(1).strip(),
        "description": desc_match.group(1).strip() if desc_match else "",
        "recipe": recipe_steps,
    }


def _suggest_via_agent(meal_text: str, calories: int, preference: str, goal: str) -> dict:
    client = mistral_helpers.get_client()
    agent_id = mistral_helpers.get_or_create_agent(CACHE_KEY, _build_agent)

    prompt = (
        f"I just ate: {meal_text} (estimated {calories} calories).\n"
        f"Dietary preference: {preference}.\n"
        f"Goal: {goal}.\n"
        "What should I eat next?"
    )
    response = client.beta.conversations.start(agent_id=agent_id, inputs=prompt)
    text = mistral_helpers.extract_text(response)
    parsed = _parse_response_text(text)
    parsed["source"] = "agent"
    parsed["tool"] = "Mistral Agents API \u2014 suggestion agent"
    return parsed


# --------------------------------------------------------------------------
# Fallback: simple rule-based templates
# --------------------------------------------------------------------------
_PLANT_PROTEIN = "marinated tofu, chickpeas, or lentils"
_ANIMAL_PROTEIN = "grilled chicken, fish, or eggs"


def _protein_for(preference: str) -> str:
    if preference.lower() in ("vegetarian", "vegan"):
        return _PLANT_PROTEIN
    return _ANIMAL_PROTEIN


def _suggest_fallback(calories: int, preference: str, goal: str) -> dict:
    protein = _protein_for(preference)

    if calories >= 700:
        meal_name = "Light Recovery Bowl"
        description = (
            "Your last meal was fairly calorie-dense, so a lighter, "
            "veggie-forward bowl helps balance out the day without "
            "leaving you hungry."
        )
        recipe = [
            f"Start with a base of mixed greens and roasted vegetables",
            f"Add a light portion of {protein}",
            "Dress with lemon juice, a drizzle of olive oil, and herbs",
            "Top with a few seeds or nuts for crunch",
        ]
    elif calories <= 300:
        meal_name = "Protein-Packed Plate"
        description = (
            "Your last meal was on the lighter side, so this next meal "
            "adds more protein and complex carbs to keep your energy steady."
        )
        recipe = [
            f"Cook a generous portion of {protein}",
            "Serve with a whole grain like quinoa or brown rice",
            "Add a side of roasted or steamed vegetables",
            "Finish with a small portion of healthy fat, like avocado",
        ]
    else:
        meal_name = "Balanced Follow-Up Meal"
        description = (
            "A balanced plate of lean protein, whole grains, and "
            "vegetables to round out your nutrition for the day."
        )
        recipe = [
            f"Grill or pan-sear {protein}",
            "Pair with a whole grain side and a colorful vegetable mix",
            "Season with herbs, garlic, and a squeeze of citrus",
        ]

    if goal.lower() == "lose weight":
        description += " Portions here lean smaller to support your weight-loss goal."
    elif goal.lower() == "gain muscle":
        description += " Feel free to size up the protein portion to support muscle gain."

    return {
        "meal_name": meal_name,
        "description": description,
        "recipe": recipe,
        "source": "fallback",
        "tool": "Local fallback suggestion engine (rule-based)",
    }


def suggest_next_meal(meal_text: str, calories: int, preference: str, goal: str) -> dict:
    """
    Suggest a healthy follow-up meal. Always returns a dict with:
    meal_name, description, recipe (list[str]), source, tool.
    """
    if config.MISTRAL_ENABLED:
        try:
            return _suggest_via_agent(meal_text, calories, preference, goal)
        except Exception as exc:  # noqa: BLE001 - deliberately broad, falls back on any failure
            logger.warning("Suggestion agent failed, falling back: %s", exc)

    return _suggest_fallback(calories, preference, goal)
