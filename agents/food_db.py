"""
A small, local calorie reference table.

This is what the app falls back on when the Mistral web-search agent can't
be reached (no API key, network error, rate limit, etc). It is obviously
no substitute for a real nutrition database or a live web search, but it
keeps the app fully usable offline and gives a reasonable estimate for
common foods.

Calorie values are rough per-typical-serving averages, not precise figures.
"""

# Longer/more specific phrases are listed first on purpose -- the matcher
# checks longer phrases before their shorter substrings so "grilled chicken
# breast" matches once instead of three overlapping times.
FOOD_CALORIES = {
    "grilled chicken breast": 165,
    "grilled chicken": 165,
    "chicken breast": 165,
    "fried chicken": 320,
    "chicken thigh": 210,
    "chicken": 200,
    "caesar salad": 350,
    "side salad": 80,
    "garden salad": 100,
    "salad": 150,
    "olive oil dressing": 120,
    "olive oil": 120,
    "brown rice": 215,
    "white rice": 205,
    "fried rice": 340,
    "rice": 200,
    "whole wheat pasta": 220,
    "pasta": 280,
    "white bread": 80,
    "whole grain bread": 90,
    "toast": 75,
    "bread": 80,
    "fried egg": 90,
    "boiled egg": 78,
    "scrambled eggs": 180,
    "eggs": 150,
    "egg": 78,
    "avocado": 240,
    "salmon": 280,
    "tuna": 180,
    "steak": 350,
    "ground beef": 250,
    "beef": 250,
    "pork chop": 240,
    "bacon": 90,
    "pepperoni pizza": 320,
    "cheese pizza": 285,
    "pizza": 285,
    "cheeseburger": 450,
    "hamburger": 350,
    "burger": 350,
    "french fries": 365,
    "fries": 365,
    "greek yogurt": 130,
    "yogurt": 150,
    "oatmeal": 150,
    "granola": 250,
    "cereal": 200,
    "banana": 105,
    "apple": 95,
    "orange": 60,
    "almonds": 160,
    "peanut butter": 190,
    "club sandwich": 450,
    "sandwich": 350,
    "chicken soup": 170,
    "vegetable soup": 130,
    "soup": 170,
    "fruit smoothie": 250,
    "protein shake": 200,
    "smoothie": 250,
    "quinoa": 220,
    "broccoli": 55,
    "sweet potato": 115,
    "mashed potato": 210,
    "baked potato": 160,
    "potato": 160,
    "tofu": 180,
    "lentils": 230,
    "chickpeas": 270,
    "whole milk": 150,
    "skim milk": 90,
    "milk": 120,
    "cheddar cheese": 110,
    "cheese": 110,
    "butter": 100,
    "sushi roll": 350,
    "sushi": 300,
    "ramen noodles": 380,
    "noodles": 300,
    "chicken curry": 420,
    "curry": 400,
    "beef tacos": 320,
    "tacos": 300,
    "burrito bowl": 450,
    "burrito": 500,
    "wrap": 350,
    "pancakes": 350,
    "waffle": 280,
    "dark chocolate": 170,
    "chocolate bar": 230,
    "ice cream": 270,
    "black coffee": 5,
    "coffee": 5,
    "latte": 150,
    "orange juice": 110,
    "red wine": 125,
    "wine": 125,
    "beer": 150,
    "almond milk": 40,
    "hummus": 160,
    "guacamole": 150,
    "spring rolls": 200,
    "fish and chips": 600,
    "stir fry": 350,
    "vegetable stir fry": 250,
}

# Sort once at import time, longest phrase first, so substring matching
# below greedily prefers the most specific match.
_SORTED_KEYS = sorted(FOOD_CALORIES.keys(), key=len, reverse=True)

DEFAULT_CALORIES = 450
DEFAULT_NOTE = (
    "No specific food keywords were recognized in the fallback database, "
    "so this is a generic average-meal estimate rather than a match on "
    "your exact dish."
)


def estimate(meal_text: str) -> dict:
    """
    Estimate calories for a free-text meal description using simple
    keyword matching against FOOD_CALORIES.

    Returns a dict with: calories (int), matched_items (list[str]),
    notes (str).
    """
    text = meal_text.lower()
    remaining = text
    matched_items = []
    total = 0

    for phrase in _SORTED_KEYS:
        if phrase in remaining:
            matched_items.append(phrase)
            total += FOOD_CALORIES[phrase]
            # Blank out the matched phrase so a shorter substring of it
            # (e.g. "chicken" inside "grilled chicken breast") isn't
            # double-counted.
            remaining = remaining.replace(phrase, " " * len(phrase))

    if not matched_items:
        return {
            "calories": DEFAULT_CALORIES,
            "matched_items": [],
            "notes": DEFAULT_NOTE,
        }

    notes = "Estimated from local food keyword matches: " + ", ".join(matched_items) + "."
    return {
        "calories": total,
        "matched_items": matched_items,
        "notes": notes,
    }
