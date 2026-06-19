# Nutrition Coach

A small Flask web app that logs your meals, estimates calories, and suggests
a healthy next meal — complete with an auto-generated image of the dish.

It's built around [Mistral's Agents API](https://docs.mistral.ai/agents/agents),
inspired by the DataCamp tutorial *"Mistral Agents API: A Guide With Demo
Project."* Where that tutorial uses Gradio, this version wraps the same idea
in a Flask web interface, and adds a fully working **local fallback** for
every step so the app is still usable without an API key.

## How it works

You type in what you just ate. The app then:

1. **Estimates calories** — a Mistral agent with the built-in `web_search`
   tool looks up a calorie estimate for your meal.
2. **Logs the meal** — the meal text, calorie estimate, and a UTC timestamp
   are appended to a local log file.
3. **Suggests your next meal** — a second Mistral agent reasons over what
   you ate, your dietary preference, and your goal, and suggests one
   healthy follow-up meal with a short recipe.
4. **Generates an image** — a third Mistral agent, equipped with the
   built-in `image_generation` tool, generates a photo of the suggested
   dish.

The result page shows exactly which tools ran for that request — including
whenever a step fell back to local logic instead of calling Mistral.

### Fallback mode

If `MISTRAL_API_KEY` isn't set (or a Mistral call fails for any reason —
network issue, rate limit, etc.), each step transparently falls back to a
local equivalent instead of failing:

| Step | Live (Mistral) | Fallback |
|---|---|---|
| Calorie estimate | `web_search` agent | Local keyword-matched food/calorie table |
| Meal logging | — (always local) | JSON Lines file with timestamp |
| Next-meal suggestion | Suggestion agent | Rule-based template suggestions |
| Dish image | `image_generation` agent | A simple card image drawn with Pillow |

This means you can clone the repo and try the whole flow immediately,
without an API key, and then add a key later to switch on the live agents.

## Project structure

```
nutrition_coach/
├── app.py                    # Flask routes and the request pipeline
├── config.py                 # Env vars, paths, dropdown options
├── mistral_helpers.py        # Shared Mistral client + agent-id caching + response parsing
├── logger.py                 # Local meal log (JSON Lines) + history stats
├── agents/
│   ├── calorie_agent.py      # web_search agent + fallback estimator
│   ├── suggestion_agent.py   # next-meal suggestion agent + rule-based fallback
│   ├── image_agent.py        # image_generation agent + Pillow placeholder fallback
│   └── food_db.py            # local keyword → calorie lookup table
├── templates/                # Jinja templates (index, result, history)
├── static/
│   ├── css/style.css
│   └── generated/            # images land here at runtime
├── data/                     # meal_log.jsonl + agents_cache.json land here at runtime
├── tests/test_app.py         # pytest suite covering every fallback path + Flask routes
├── requirements.txt
├── .env.example
└── .gitignore
```

## Setup

### 1. Requirements

- Python 3.10+
- A [Mistral API key](https://console.mistral.ai/) (optional — the app runs
  in fallback mode without one)

### 2. Install

```bash
git clone <your-repo-url>
cd nutrition_coach
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure (optional)

```bash
cp .env.example .env
```

Edit `.env` and add your key:

```
MISTRAL_API_KEY=your_key_here
MISTRAL_MODEL=mistral-medium-latest
```

Leave `MISTRAL_API_KEY` blank to run entirely in fallback mode.

### 4. Run

```bash
python3 app.py
```

Then open **http://127.0.0.1:5000** in your browser.

## Usage

1. On the home page, describe your meal (e.g. *"Grilled chicken breast with
   a side salad and olive oil dressing"*), optionally add your name, pick a
   dietary preference and a goal, and submit.
2. The result page shows your calorie estimate, confirms the meal was
   logged, suggests a follow-up meal with an image and recipe, and lists
   exactly which tools were used (live or fallback) for that request.
3. Visit **History** to see every meal you've logged, with running totals.

## Running the tests

The test suite forces fallback mode so it runs fully offline — no API key
or network access required:

```bash
pip install pytest
pytest
```

## Notes on the Mistral Agents API

- Agents are created once and their ids are cached locally in
  `data/agents_cache.json`, so the app doesn't recreate them on every
  restart. Delete that file if you change an agent's instructions in code
  and want a fresh agent.
- Web search and image generation are billed per call by Mistral — check
  current pricing on the [Mistral pricing page](https://mistral.ai/pricing)
  before running this against a production API key at scale.
- This project uses the stable `client.beta.agents` / `client.beta.conversations`
  endpoints from the `mistralai` Python SDK (`pip install mistralai`).

## Pushing this to GitHub

```bash
cd nutrition_coach
git init
git add .
git commit -m "Initial commit: Nutrition Coach with Mistral Agents API"
git branch -M main
git remote add origin <your-empty-github-repo-url>
git push -u origin main
```

The `.gitignore` already excludes your `.env` file, the local meal log, the
agent id cache, and generated images, so secrets and runtime data won't be
committed.

## Limitations

- The fallback calorie estimator is keyword-based and approximate — it's a
  safety net, not a nutrition database.
- The fallback image is a simple drawn placeholder card, not a real food
  photo — only the live `image_generation` agent produces an actual image.
- This is a demo/learning project, not a medical or dietary tool. Calorie
  estimates (live or fallback) are approximate and shouldn't be relied on
  for managing a health condition.

## License

MIT — use this however you'd like.
