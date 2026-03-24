"""Many Opinions — Multi-LLM MCP server with streamable HTTP support."""

import os
import sys

from dotenv import load_dotenv
from loguru import logger
from mcp.server.fastmcp import FastMCP

from config import PERSONALITIES, get_available_models, reload_models
from opinions import collect_opinions as _collect_opinions
from opinions import compare_opinions as _compare_opinions
from opinions import get_opinion, list_models

load_dotenv()

logger.remove()
logger.add(
    sys.stderr,
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format=(
        "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    ),
)

try:
    port = int(os.environ.get("PORT", "8000"))
except ValueError:
    logger.warning("Invalid PORT environment variable. Defaulting to 8000.")
    port = 8000

mcp = FastMCP(
    "many-opinions",
    host=os.environ.get("HOST", "0.0.0.0"),
    port=port,
    stateless_http=True,
    json_response=True,
    instructions=(
        "Get second opinions from multiple AI providers. Use ask_opinion for a single model, "
        "compare_opinions to compare across models, and list_available_models to see what's available."
    ),
)


@mcp.tool()
async def ask_opinion(
    prompt: str,
    model: str | None = None,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Get an opinion from an AI model.

    Args:
        prompt: Your question or topic to get an opinion on.
        model: LiteLLM model string (e.g. "openai/gpt-4o", "gemini/gemini-2.5-flash"). If omitted, uses best available.
        personality: Response style — one of: honest, friend, coach, wise, creative.
        temperature: Creativity level (0.0 = deterministic, 2.0 = very creative). Default 0.7.
        max_tokens: Maximum response length. Default 4096.
    """
    return await get_opinion(
        prompt=prompt,
        model=model,
        personality=personality,
        temperature=temperature,
        max_tokens=max_tokens,
    )


@mcp.tool()
async def compare_opinions(
    prompt: str,
    models: list[str] | None = None,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Compare opinions from multiple AI models side by side.

    Args:
        prompt: Your question or topic to compare opinions on.
        models: List of LiteLLM model strings to compare. If omitted, picks top 3 available models from different providers.
        personality: Response style — one of: honest, friend, coach, wise, creative.
        temperature: Creativity level (0.0-2.0). Default 0.7.
        max_tokens: Maximum response length per model. Default 4096.
    """
    return await _compare_opinions(
        prompt=prompt,
        models=models,
        personality=personality,
        temperature=temperature,
        max_tokens=max_tokens,
    )


@mcp.tool()
async def collect_opinions(
    prompt: str,
    count: int = 3,
    high_quality: bool = False,
    personality: str = "honest",
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """Poll multiple AI models for opinions, one from each provider.

    Args:
        prompt: Your question or topic to collect opinions on.
        count: Number of AI models to poll. Default 3.
        high_quality: If true, select only premium models (quality > 92). If false (default), select from broader pool (quality > 85).
        personality: Response style — one of: honest, friend, coach, wise, creative.
        temperature: Creativity level (0.0-2.0). Default 0.7.
        max_tokens: Maximum response length per model. Default 4096.
    """
    return await _collect_opinions(
        prompt=prompt,
        count=count,
        high_quality=high_quality,
        personality=personality,
        temperature=temperature,
        max_tokens=max_tokens,
    )


@mcp.tool()
async def list_available_models() -> str:
    """List all configured AI models grouped by provider, with quality scores."""
    return list_models()


@mcp.tool()
async def list_personalities() -> str:
    """List available personality styles for opinions."""
    lines = []
    for name, prompt in PERSONALITIES.items():
        lines.append(f"**{name}**: {prompt[:80]}...")
    return "\n".join(lines)





@mcp.tool()
async def reload_model_config() -> str:
    """Reload models from models.json. Call after editing the file to pick up changes."""
    reload_models()
    from config import MODEL_CATALOG
    return f"Reloaded {len(MODEL_CATALOG)} models from models.json."


def main():
    logger.debug("Initializing server dependencies and environments.")
    if not get_available_models():
        logger.critical("No AI models found! Please ensure models.json is valid and API key environment variables are set.")

    transport = os.environ.get("MCP_TRANSPORT", "streamable-http")
    logger.info("Starting FastMCP server with transport='{}'", transport)
    mcp.run(transport=transport)
    logger.info("FastMCP server shutdown.")


if __name__ == "__main__":
    main()
