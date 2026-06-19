"""
Tests for the fallback logic and the Flask routes.

These tests deliberately force config.MISTRAL_ENABLED = False so they run
fully offline, without a Mistral API key. That's exactly the path the app
takes whenever the API is unavailable, so it's the most important path to
keep correct.

Run with:  pytest
"""

import pytest


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    """Point every on-disk path at a temp dir and force fallback mode."""
    import config

    monkeypatch.setattr(config, "MISTRAL_ENABLED", False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "MEAL_LOG_FILE", tmp_path / "meal_log.jsonl")
    monkeypatch.setattr(config, "AGENTS_CACHE_FILE", tmp_path / "agents_cache.json")

    images_dir = tmp_path / "generated"
    images_dir.mkdir()
    monkeypatch.setattr(config, "GENERATED_IMAGES_DIR", images_dir)

    return config


def test_food_db_matches_known_food():
    from agents import food_db

    result = food_db.estimate("Grilled chicken breast with a side salad")
    assert result["calories"] > 0
    assert "grilled chicken breast" in result["matched_items"]
    assert "side salad" in result["matched_items"]


def test_food_db_default_for_unknown_food():
    from agents import food_db

    result = food_db.estimate("xyzzy unrecognizable dish 123")
    assert result["calories"] == food_db.DEFAULT_CALORIES
    assert result["matched_items"] == []


def test_calorie_agent_uses_fallback_when_disabled(isolated_config):
    from agents import calorie_agent

    result = calorie_agent.estimate_calories("a bowl of oatmeal with banana")
    assert result["source"] == "fallback"
    assert result["calories"] > 0
    assert "fallback" in result["tool"].lower()


def test_suggestion_fallback_returns_required_fields(isolated_config):
    from agents import suggestion_agent

    result = suggestion_agent.suggest_next_meal(
        meal_text="a large cheeseburger and fries",
        calories=900,
        preference="Vegetarian",
        goal="Lose weight",
    )
    assert result["source"] == "fallback"
    assert result["meal_name"]
    assert result["description"]
    assert isinstance(result["recipe"], list) and len(result["recipe"]) >= 3
    # Vegetarian preference should steer away from meat-based suggestions
    assert "chicken" not in " ".join(result["recipe"]).lower()


def test_image_fallback_creates_a_file(isolated_config):
    from agents import image_agent

    result = image_agent.generate_meal_image("Light Recovery Bowl", "A fresh veggie bowl.")
    assert result["source"] == "fallback"
    full_path = isolated_config.GENERATED_IMAGES_DIR / result["image_path"].split("/")[-1]
    assert full_path.exists()
    assert full_path.stat().st_size > 0


def test_logger_round_trip(isolated_config):
    import logger as meal_logger

    record = meal_logger.log_meal({"meal_text": "test meal", "calories": 123})
    assert record["id"]
    assert record["timestamp"]

    records = meal_logger.read_all_logs()
    assert len(records) == 1
    assert records[0]["meal_text"] == "test meal"

    stats = meal_logger.compute_stats(records)
    assert stats["total_meals"] == 1
    assert stats["total_calories"] == 123


def test_flask_index_loads():
    import app as flask_app_module

    client = flask_app_module.app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"What did you just eat" in response.data


def test_flask_log_route_full_pipeline(isolated_config):
    import app as flask_app_module

    client = flask_app_module.app.test_client()
    response = client.post(
        "/log",
        data={
            "meal_text": "grilled salmon with brown rice",
            "user_name": "Test User",
            "preference": "No restrictions",
            "goal": "General health",
        },
    )
    assert response.status_code == 200
    assert b"kcal" in response.data
    assert b"Tools used for this request" in response.data


def test_flask_history_loads():
    import app as flask_app_module

    client = flask_app_module.app.test_client()
    response = client.get("/history")
    assert response.status_code == 200
