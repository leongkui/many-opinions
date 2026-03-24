"""Core opinion logic using LiteLLM for unified LLM access."""

import asyncio
import time

import litellm
from litellm import acompletion
from loguru import logger

from config import LLM_TIMEOUT, PERSONALITIES, get_available_models, get_best_model, get_provider, is_provider_configured


async def get_opinion(
    prompt: str,
    model: str | None = None,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Get an opinion from a specific model or the best available one."""
    logger.debug("Entering get_opinion (model={}, personality={})", model, personality)
    if not model:
        model = get_best_model()
        if not model:
            logger.error("Failed to auto-select model: No API providers configured.")
            return "Error: No AI providers configured. Set API keys in your environment."
        logger.debug("Decision: Auto-selected best model '{}'", model)

    provider = get_provider(model)
    if not is_provider_configured(provider):
        return f"Error: Provider '{provider}' is not configured. Set {provider.upper()}_API_KEY."

    system_prompt = PERSONALITIES.get(personality, PERSONALITIES["honest"])

    messages = [{"role": "system", "content": system_prompt}]
    messages.append({"role": "user", "content": prompt})

    logger.debug("Dependency entry: calling acompletion for model '{}'", model)
    logger.info("[{}] Sending request (timeout={}s, max_tokens={}, temp={:.1f})", model, LLM_TIMEOUT, max_tokens, temperature)
    start = time.monotonic()

    try:
        response = await acompletion(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=LLM_TIMEOUT,
        )
        elapsed = time.monotonic() - start
        content = response.choices[0].message.content
        usage = getattr(response, "usage", None)
        tokens_info = ""
        if usage:
            tokens_info = f", tokens: {usage.prompt_tokens}in/{usage.completion_tokens}out"

        logger.debug("Dependency exit: acompletion successful for '{}'", model)
        logger.info("[{}] Response received in {:.1f}s (len={}{})", model, elapsed, len(content or ""), tokens_info)

        return content
    except litellm.Timeout as e:
        elapsed = time.monotonic() - start
        logger.error("[{}] Timeout after {:.1f}s: {}", model, elapsed, e)
        raise RuntimeError(f"Model {model} timed out after {elapsed:.1f}s. Please try again.") from e
    except litellm.AuthenticationError as e:
        elapsed = time.monotonic() - start
        logger.error("[{}] Authentication error after {:.1f}s: {}", model, elapsed, e)
        raise RuntimeError(f"Authentication failed for {model}. Please check your API key.") from e
    except litellm.RateLimitError as e:
        elapsed = time.monotonic() - start
        logger.error("[{}] Rate limit hit after {:.1f}s: {}", model, elapsed, e)
        raise RuntimeError(f"Rate limit exceeded for {model}. Please try again later.") from e
    except litellm.APIConnectionError as e:
        elapsed = time.monotonic() - start
        logger.error("[{}] Connection error after {:.1f}s: {}", model, elapsed, e)
        raise RuntimeError(f"Could not connect to provider for {model}.") from e
    except Exception as e:
        elapsed = time.monotonic() - start
        logger.error("[{}] Unexpected error after {:.1f}s: {}", model, elapsed, e)
        raise RuntimeError(f"Unexpected error calling {model}: {e}") from e


async def compare_opinions(
    prompt: str,
    models: list[str] | None = None,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Get opinions from multiple models and format as a comparison."""
    if not models:
        available = get_available_models()
        # Pick top 3 by quality score from different providers
        seen_providers = set()
        models = []
        for model_id, _, _score in sorted(available, key=lambda m: m[2], reverse=True):
            provider = get_provider(model_id)
            if provider not in seen_providers:
                models.append(model_id)
                seen_providers.add(provider)
            if len(models) >= 3:
                break
        logger.debug("Decision: selected top {} models for comparison: {}", len(models), models)

    if not models:
        logger.error("compare_opinions failed: No AI providers configured.")
        return "Error: No AI providers configured."

    logger.info("Comparing {} models: {}", len(models), ", ".join(models))
    start = time.monotonic()

    tasks = [
        get_opinion(prompt, model=m, personality=personality, temperature=temperature, max_tokens=max_tokens)
        for m in models
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    elapsed = time.monotonic() - start
    logger.info("All %d comparisons completed in %.1fs", len(models), elapsed)

    parts = []
    for model, result in zip(models, results, strict=True):
        if isinstance(result, Exception):
            parts.append(f"## {model}\n\nError: {result}\n")
        else:
            parts.append(f"## {model}\n\n{result}\n")

    return "\n---\n\n".join(parts)


def select_models(count: int, high_quality: bool) -> list[str]:
    """Select models from different providers based on quality tier.

    high_quality=True: models with quality > 92
    high_quality=False: models with quality > 85
    One model per provider, highest quality first.
    """
    threshold = 92 if high_quality else 85
    available = get_available_models()
    candidates = [
        (model_id, name, score)
        for model_id, name, score in available
        if score > threshold
    ]

    # Pick one per provider, sorted by quality descending
    seen_providers: set[str] = set()
    selected: list[str] = []
    for model_id, _, _ in sorted(candidates, key=lambda m: m[2], reverse=True):
        provider = get_provider(model_id)
        if provider not in seen_providers:
            selected.append(model_id)
            seen_providers.add(provider)
        if len(selected) >= count:
            break

    return selected


async def collect_opinions(
    prompt: str,
    count: int = 3,
    high_quality: bool = False,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Poll multiple AI models for opinions, one per provider.

    Selects models based on quality tier:
      high_quality=True:  quality > 92 (premium models)
      high_quality=False: quality > 85 (default, broader selection)
    """
    models = select_models(count, high_quality)
    if not models:
        tier = "high (>92)" if high_quality else "standard (>85)"
        logger.error("collect_opinions failed: exact provider match failed for tier %s", tier)
        return f"Error: No models available at {tier} quality tier. Check your API keys and models.json."

    tier_label = "high" if high_quality else "standard"
    logger.debug("Decision: Will poll models '{}' for tier '{}'", models, tier_label)
    logger.info("Collecting {} opinions ({} quality): {}", len(models), tier_label, ", ".join(models))
    start = time.monotonic()

    tasks = [
        get_opinion(prompt, model=m, personality=personality, temperature=temperature, max_tokens=max_tokens)
        for m in models
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    elapsed = time.monotonic() - start
    succeeded = sum(1 for r in results if not isinstance(r, Exception))
    logger.info("Collected {}/{} opinions in {:.1f}s", succeeded, len(models), elapsed)

    parts = [f"*Collected {len(models)} opinions ({tier_label} quality tier)*\n"]
    for model, result in zip(models, results, strict=True):
        if isinstance(result, Exception):
            parts.append(f"## {model}\n\nError: {result}\n")
        else:
            parts.append(f"## {model}\n\n{result}\n")

    return "\n---\n\n".join(parts)


def list_models() -> str:
    """List all available models grouped by provider."""
    available = get_available_models()
    if not available:
        return "No AI providers configured. Set API keys in your environment."

    by_provider: dict[str, list[tuple[str, str, int]]] = {}
    for model_id, name, score in available:
        provider = get_provider(model_id)
        by_provider.setdefault(provider, []).append((model_id, name, score))

    lines = []
    for provider, models in sorted(by_provider.items()):
        lines.append(f"### {provider}")
        for model_id, name, score in sorted(models, key=lambda m: m[2], reverse=True):
            lines.append(f"  - `{model_id}` — {name} (quality: {score})")
    return "\n".join(lines)
