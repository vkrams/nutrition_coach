"""
Nutrition Coach -- Flask web app.

Pipeline triggered by POST /log:
  1. Estimate calories for the meal (web search agent, or local fallback)
  2. Log the meal locally (text, calories, timestamp)
  3. Suggest a healthy next meal (suggestion agent, or rule-based fallback)
  4. Generate an image of the suggested meal (image_generation agent, or a
     drawn placeholder)

Every step records which tool actually ran so the result page can show a
clear "tools used" summary, including whenever a fallback kicked in.
"""

import logging

from flask import Flask, redirect, render_template, request, url_for

import config
import logger as meal_logger
from agents import calorie_agent, image_agent, suggestion_agent

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nutrition_coach.app")

app = Flask(__name__)
app.config["SECRET_KEY"] = config.FLASK_SECRET_KEY


def _build_tools_used(calorie_result, suggestion_result, image_result) -> list:
    def status_for(source: str, live_value: str) -> str:
        return "Live" if source == live_value else "Fallback"

    return [
        {
            "step": "1. Calorie estimate",
            "tool": calorie_result["tool"],
            "status": status_for(calorie_result["source"], "web_search"),
        },
        {
            "step": "2. Meal logging",
            "tool": "Local JSON Lines logger (no API call)",
            "status": "Used",
        },
        {
            "step": "3. Next-meal suggestion",
            "tool": suggestion_result["tool"],
            "status": status_for(suggestion_result["source"], "agent"),
        },
        {
            "step": "4. Dish image",
            "tool": image_result["tool"],
            "status": status_for(image_result["source"], "image_generation"),
        },
    ]


@app.route("/")
def index():
    return render_template(
        "index.html",
        preferences=config.DIETARY_PREFERENCES,
        goals=config.GOALS,
        mistral_enabled=config.MISTRAL_ENABLED,
    )


@app.route("/log", methods=["POST"])
def log_meal_route():
    meal_text = request.form.get("meal_text", "").strip()
    user_name = request.form.get("user_name", "").strip() or "Guest"
    preference = request.form.get("preference", "No restrictions")
    goal = request.form.get("goal", "General health")

    if not meal_text:
        return redirect(url_for("index"))

    # 1. Calorie estimate
    calorie_result = calorie_agent.estimate_calories(meal_text)

    # 2. Log the meal locally
    record = meal_logger.log_meal(
        {
            "user_name": user_name,
            "meal_text": meal_text,
            "calories": calorie_result["calories"],
            "calorie_source": calorie_result["source"],
            "preference": preference,
            "goal": goal,
        }
    )

    # 3. Suggest a healthy next meal
    suggestion_result = suggestion_agent.suggest_next_meal(
        meal_text=meal_text,
        calories=calorie_result["calories"],
        preference=preference,
        goal=goal,
    )

    # 4. Generate (or draw a placeholder for) an image of the suggestion
    image_result = image_agent.generate_meal_image(
        meal_name=suggestion_result["meal_name"],
        description=suggestion_result["description"],
    )

    tools_used = _build_tools_used(calorie_result, suggestion_result, image_result)

    return render_template(
        "result.html",
        record=record,
        calorie_result=calorie_result,
        suggestion_result=suggestion_result,
        image_result=image_result,
        tools_used=tools_used,
    )


@app.route("/history")
def history():
    records = meal_logger.read_all_logs()
    stats = meal_logger.compute_stats(records)
    return render_template("history.html", records=records, stats=stats)


if __name__ == "__main__":
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=config.FLASK_DEBUG)
