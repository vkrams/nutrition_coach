"""
Meal image agent.

Primary path: a Mistral agent equipped with the built-in `image_generation`
tool (Black Forest Labs FLUX under the hood) generates a photo of the
suggested dish. The generated file is downloaded via the Files API and
saved into static/generated/ so Flask can serve it.

Fallback path: if Mistral isn't configured or generation fails, we draw a
simple placeholder "recipe card" locally with Pillow so the page still has
something visual to show.
"""

import logging
import uuid

from PIL import Image, ImageDraw, ImageFont

import config
import mistral_helpers

logger = logging.getLogger("nutrition_coach.image_agent")

CACHE_KEY = "image_agent"

INSTRUCTIONS = """You are a food photography assistant.

When given the name and description of a dish, use the image_generation
tool to create a single appetizing, realistic, overhead-angle food
photograph of that dish on a clean plate or bowl, well lit, no text or
watermarks in the image.
"""


def _build_agent(client):
    return client.beta.agents.create(
        model=config.MISTRAL_MODEL,
        name="Meal Image Agent",
        description="Generates a photo of a suggested dish using the image_generation tool.",
        instructions=INSTRUCTIONS,
        tools=[{"type": "image_generation"}],
        completion_args={"temperature": 0.4},
    )


def _generate_via_agent(meal_name: str, description: str) -> dict:
    client = mistral_helpers.get_client()
    agent_id = mistral_helpers.get_or_create_agent(CACHE_KEY, _build_agent)

    prompt = f"Generate a food photo for: {meal_name}. {description}"
    response = client.beta.conversations.start(agent_id=agent_id, inputs=prompt)

    file_ids = mistral_helpers.extract_file_ids(response)
    if not file_ids:
        raise ValueError("Image agent response did not contain a generated file.")

    image_bytes = mistral_helpers.download_file_bytes(client, file_ids[0])

    filename = f"{uuid.uuid4().hex}.png"
    out_path = config.GENERATED_IMAGES_DIR / filename
    out_path.write_bytes(image_bytes)

    return {
        "image_path": f"generated/{filename}",
        "source": "image_generation",
        "tool": "Mistral Agents API \u2014 image_generation",
    }


# --------------------------------------------------------------------------
# Fallback: a simple drawn placeholder card
# --------------------------------------------------------------------------
_PALETTE = [
    ("#8C3061", "#F4E3D7"),  # berry / cream
    ("#3E6259", "#EAF0E3"),  # forest / sage
    ("#B5651D", "#FBF3E6"),  # spice / cream
]


def _load_font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        # Older Pillow versions don't support the `size` kwarg on load_default
        return ImageFont.load_default()


def _wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _generate_placeholder(meal_name: str, description: str) -> dict:
    width, height = 800, 760
    fg, bg = _PALETTE[hash(meal_name) % len(_PALETTE)]

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    # Decorative plate circle, drawn purely with shapes (no external assets).
    plate_radius = 180
    cx, cy = width // 2, 210
    draw.ellipse(
        (cx - plate_radius, cy - plate_radius, cx + plate_radius, cy + plate_radius),
        fill=fg,
    )
    draw.ellipse(
        (cx - plate_radius + 22, cy - plate_radius + 22, cx + plate_radius - 22, cy + plate_radius - 22),
        fill=bg,
    )

    title_font = _load_font(32)
    body_font = _load_font(20)
    caption_font = _load_font(16)

    title_lines = _wrap_text(draw, meal_name, title_font, plate_radius * 1.6)
    line_height = 40
    start_y = cy - (len(title_lines) * line_height) // 2
    for i, line in enumerate(title_lines):
        w = draw.textlength(line, font=title_font)
        draw.text((cx - w / 2, start_y + i * line_height), line, fill=fg, font=title_font)

    desc_lines = _wrap_text(draw, description, body_font, width - 120)[:5]
    desc_line_height = 28
    desc_y = cy + plate_radius + 50
    for i, line in enumerate(desc_lines):
        w = draw.textlength(line, font=body_font)
        draw.text((cx - w / 2, desc_y + i * desc_line_height), line, fill="#2B2B2B", font=body_font)

    caption = "AI-suggested meal \u00b7 placeholder image (no image_generation API call)"
    caption_y = max(desc_y + len(desc_lines) * desc_line_height + 30, height - 50)
    w = draw.textlength(caption, font=caption_font)
    draw.text((cx - w / 2, caption_y), caption, fill="#777777", font=caption_font)

    filename = f"{uuid.uuid4().hex}.png"
    out_path = config.GENERATED_IMAGES_DIR / filename
    img.save(out_path, "PNG")

    return {
        "image_path": f"generated/{filename}",
        "source": "fallback",
        "tool": "Local placeholder image (drawn with Pillow)",
    }


def generate_meal_image(meal_name: str, description: str) -> dict:
    """
    Generate an image for the suggested meal. Always returns a dict with:
    image_path (relative to /static/), source, tool.
    """
    if config.MISTRAL_ENABLED:
        try:
            return _generate_via_agent(meal_name, description)
        except Exception as exc:  # noqa: BLE001 - deliberately broad, falls back on any failure
            logger.warning("Image generation agent failed, falling back: %s", exc)

    return _generate_placeholder(meal_name, description)
