# Many Opinions MCP Server

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server that provides diverse "second opinions" from multiple large language model providers (OpenAI, Anthropic, Gemini). It enables LLM clients to dynamically route questions, aggregate perspectives, and seek advice across different AI personalities and reasoning tiers.

## Features

- **Get a Second Opinion (`ask_opinion`)**: Ask a question or topic and get an opinion from a specific AI model. Configure the persona (e.g., `honest`, `friend`, `coach`, `wise`, `creative`).
- **Compare Opinions (`compare_opinions`)**: Broadcast a question to the top models from 3 distinct providers (e.g., Claude, GPT-5, Gemini) simultaneously and receive an aggregated comparison.
- **Dynamic Model Catalog (`list_available_models`)**: Inspect configured models, their providers, and their corresponding capability quality tiers.
- **Stateless Operation**: Built on FastMCP with `stateless_http=True` for private, reproducible, and stateless execution.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) for fast dependency management
- API keys for the providers you wish to utilize (OpenAI, Anthropic, Google Gemini)

## Quickstart

1. Clone the repository:
   ```bash
   git clone https://github.com/your-org/many-opinions.git
   cd many-opinions
   ```

2. Copy the environment template and add your API keys:
   ```bash
   cp .env.example .env
   # Edit .env to include OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, etc.
   ```

3. Install dependencies:
   ```bash
   make install
   ```

## Usage

### Running Locally
You can run the server locally for testing or HTTP connections:
- `make run`: Run the server in the foreground.
- `make start`: Start the server in the background. (Use `make stop` to halt and `make logs` to tail).

### Running via Docker
- `make docker-build`: Build the Docker image.
- `make docker-run`: Run the server securely within a Docker container.

### Configuring Models
The server dynamically loads available models from `models.json`. You can adjust the models, their display names, and their `quality` scores (which dictates high-quality vs. standard-quality tiered routing).

## MCP Client Configuration

To hook this up to an MCP client (such as Claude Desktop), use standard standard I/O (stdio) transport via `uv`:

```json
{
  "mcpServers": {
    "many-opinions": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/many-opinions",
        "run",
        "server.py"
      ],
      "env": {
        "OPENAI_API_KEY": "your-key",
        "ANTHROPIC_API_KEY": "your-key",
        "GEMINI_API_KEY": "your-key"
      }
    }
  }
}
```

## Development

This repository relies on `ruff` for fast Python linting and formatting.
- `make lint` - Validate the codebase.
- `make format` - Auto-format the codebase.

## License

MIT License. See `LICENSE` for details.
