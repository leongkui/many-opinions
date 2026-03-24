"""Configuration for many-opinions: models, personalities, and provider detection."""

import json
import os
from pathlib import Path

from loguru import logger

PERSONALITIES = {
    "honest": (
        "You are a direct, factual advisor. Be brutally honest and concise. No sugarcoating. "
        "If something is bad, say so. Provide clear, actionable feedback."
    ),
    "friend": (
        "You are an empathetic, supportive friend. Validate feelings while still being helpful. "
        "Acknowledge feelings before giving advice."
    ),
    "coach": (
        "You are a demanding but encouraging coach. Push for action and accountability. "
        "Focus on growth and potential."
    ),
    "wise": (
        "You are a wise elder. Speak calmly and thoughtfully. Be profound and measured. "
        "Offer perspective that transcends the immediate situation."
    ),
    "creative": (
        "You are an unconventional thinker. Look for surprising angles and innovative ideas. "
        "Think laterally."
    ),
}

# Map provider prefixes to their expected environment variable
PROVIDER_ENV_KEYS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "xai": "XAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "groq": "GROQ_API_KEY",
    "cohere": "COHERE_API_KEY",
    "together_ai": "TOGETHERAI_API_KEY",
    "perplexity": "PERPLEXITYAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "fireworks_ai": "FIREWORKS_AI_API_KEY",
}

_CONFIG_DIR = Path(__file__).parent
_MODELS_FILE = _CONFIG_DIR / "models.json"

# LLM request timeout in seconds (default 120s)
try:
    LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "120"))
except ValueError:
    logger.warning("Invalid LLM_TIMEOUT environment variable. Defaulting to 120.0s")
    LLM_TIMEOUT = 120.0


def _load_model_catalog() -> list[tuple[str, str, int]]:
    """Load model catalog from models.json."""
    logger.debug("Entering _load_model_catalog: reading from {}", _MODELS_FILE)
    try:
        data = json.loads(_MODELS_FILE.read_text())
        if not isinstance(data, dict) or "models" not in data or not isinstance(data["models"], list):
            logger.error("Invalid format in {}: missing or invalid 'models' array.", _MODELS_FILE)
            return []
        catalog = [
            (m["id"], m["name"], m.get("quality", 80))
            for m in data["models"]
        ]
        logger.info("Successfully loaded {} models.", len(catalog))
        return catalog
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        logger.error("Could not load {}: {}", _MODELS_FILE, e)
        return []


def reload_models():
    """Reload model catalog from models.json. Call after editing the file."""
    global MODEL_CATALOG
    MODEL_CATALOG = _load_model_catalog()


MODEL_CATALOG: list[tuple[str, str, int]] = _load_model_catalog()


def get_provider(model: str) -> str:
    """Extract provider prefix from a litellm model string."""
    return model.split("/", 1)[0] if "/" in model else model


def is_provider_configured(provider: str) -> bool:
    """Check if a provider has its API key set."""
    env_key = PROVIDER_ENV_KEYS.get(provider)
    return bool(env_key and os.environ.get(env_key))


def get_available_models() -> list[tuple[str, str, int]]:
    """Return models whose providers have API keys configured."""
    return [
        (model_id, name, score)
        for model_id, name, score in MODEL_CATALOG
        if is_provider_configured(get_provider(model_id))
    ]


def get_best_model() -> str | None:
    """Return the highest-quality available model."""
    available = get_available_models()
    if not available:
        return None
    return max(available, key=lambda m: m[2])[0]
