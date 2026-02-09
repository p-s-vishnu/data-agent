# Data Analysis Agent

A production-level data analysis agent that translates natural language questions into SQL queries, analyses the results, and returns actionable insights.

Built with **LangGraph**, **FastAPI**, **Redis**, **LiteLLM**, and **MCP**.

![UI](image.png)

## Architecture

```
User -> FastAPI -> LangGraph Agent -> Tools (SQL, Analysis)
                       |                     |
                       v                     v
                  LiteLLM Proxy         PostgreSQL
                  (any LLM provider)
                       |
                  Redis (memory + cache)
```


## Quick Start

```bash
# 1. Clone and configure
git clone https://github.com/p-s-vishnu/data-agent.git
cd data-agent
cp .env.example .env
# Edit .env and add your LLM API key

# 2. Start all services
docker compose up --build

# 3. Ask a question
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What are the top 5 products by revenue?", "conversation_id": "test-1"}'
```

## Services

| Service        | Port | Description                              |
| -------------- | ---- | ---------------------------------------- |
| agent-api      | 8000 | FastAPI application with LangGraph agent |
| litellm-proxy  | 4000 | Provider-agnostic LLM gateway            |
| redis          | 6379 | Conversation memory and query cache      |
| postgres       | 5432 | E-commerce sample database               |

## API Endpoints

| Method | Path                          | Description              |
| ------ | ----------------------------- | ------------------------ |
| POST   | `/api/chat`                   | Send a message           |
| POST   | `/api/chat/stream`            | Stream response (SSE)    |
| GET    | `/api/conversations/{id}`     | Retrieve history         |
| DELETE | `/api/conversations/{id}`     | Clear a conversation     |
| GET    | `/health`                     | Health check             |

## MCP Server

The agent's tools are also exposed via MCP for use with compatible clients (Claude Desktop, Cursor, etc.):

```json
{
  "mcpServers": {
    "data-agent": {
      "command": "python",
      "args": ["-m", "app.mcp.server"]
    }
  }
}
```

## Switching LLM Providers

Edit `litellm/config.yaml` to add or swap providers. The agent code does not change — LiteLLM handles the translation.

## Development

```bash
uv sync --all-extras
uv run pytest
```
