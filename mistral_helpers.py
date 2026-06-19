"""
Thin helper layer around the Mistral Agents API.

This module intentionally does NOT decide what each agent's job is -- that
lives in agents/*.py. It only handles the plumbing that every agent needs:

* a single shared Mistral client
* creating an agent once and caching its id on disk so we don't create a
  fresh agent every time the Flask app restarts
* pulling plain text and generated-file ids out of a conversation response,
  since the SDK can return either a bare string or a list of typed content
  chunks depending on what the model/tool did
"""

import json
import logging
import threading

import config

logger = logging.getLogger("nutrition_coach.mistral")

_client_lock = threading.Lock()
_client = None


def get_client():
    """Return a shared Mistral client, or None if no API key is configured."""
    global _client
    if not config.MISTRAL_ENABLED:
        return None

    with _client_lock:
        if _client is None:
            # Imported lazily so the whole app still runs (in fallback mode)
            # even on machines where the `mistralai` package isn't installed.
            from mistralai.client import Mistral

            _client = Mistral(api_key=config.MISTRAL_API_KEY)
        return _client


# --------------------------------------------------------------------------
# Agent id caching
# --------------------------------------------------------------------------
def _read_cache() -> dict:
    if not config.AGENTS_CACHE_FILE.exists():
        return {}
    try:
        return json.loads(config.AGENTS_CACHE_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def _write_cache(cache: dict) -> None:
    config.AGENTS_CACHE_FILE.write_text(json.dumps(cache, indent=2))


def get_or_create_agent(cache_key: str, build_fn):
    """
    Return a cached agent id for `cache_key`, creating it with `build_fn`
    (a zero-arg callable that calls client.beta.agents.create(...) and
    returns the Agent object) the first time it's needed.

    If a cached id has gone stale (e.g. the agent was deleted on the
    Mistral side), we transparently recreate it.
    """
    client = get_client()
    if client is None:
        raise RuntimeError("Mistral client is not configured (no API key).")

    cache = _read_cache()
    agent_id = cache.get(cache_key)

    if agent_id:
        try:
            client.beta.agents.get(agent_id=agent_id)
            return agent_id
        except Exception:
            logger.info("Cached agent '%s' (%s) is stale, recreating.", cache_key, agent_id)

    agent = build_fn(client)
    cache[cache_key] = agent.id
    _write_cache(cache)
    return agent.id


# --------------------------------------------------------------------------
# Response parsing
# --------------------------------------------------------------------------
def extract_text(response) -> str:
    """
    Concatenate every piece of plain text found in a conversation response,
    regardless of whether the SDK gave us bare strings or TextChunk objects.
    """
    pieces = []
    for entry in getattr(response, "outputs", []) or []:
        content = getattr(entry, "content", None)
        if content is None:
            continue
        if isinstance(content, str):
            pieces.append(content)
            continue
        for chunk in content:
            text = getattr(chunk, "text", None)
            if text:
                pieces.append(text)
    return "\n".join(pieces).strip()


def extract_file_ids(response) -> list:
    """Return every generated-file id (e.g. images) attached to a response."""
    file_ids = []
    for entry in getattr(response, "outputs", []) or []:
        content = getattr(entry, "content", None)
        if not content or isinstance(content, str):
            continue
        for chunk in content:
            file_id = getattr(chunk, "file_id", None)
            if file_id:
                file_ids.append(file_id)
    return file_ids


def download_file_bytes(client, file_id: str) -> bytes:
    """Download a file created by a tool (e.g. image_generation) as bytes."""
    result = client.files.download(file_id=file_id)
    # Depending on SDK version this is either an httpx.Response (use
    # `.content`) or a stream-like object (use `.read()`).
    if hasattr(result, "content"):
        return result.content
    return result.read()
