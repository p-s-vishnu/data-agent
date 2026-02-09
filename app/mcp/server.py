"""MCP server exposing the data agent's tools to external clients."""

import asyncio
import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.tools.analysis_tool import analyse_results
from app.tools.sql_tool import query_database

server = Server("data-agent")

engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="query_database",
            description=(
                "Execute a read-only SQL SELECT query against the e-commerce "
                "database. Returns rows as JSON. Tables: customers, products, orders."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "A SELECT SQL query",
                    }
                },
                "required": ["sql"],
            },
        ),
        Tool(
            name="analyse_results",
            description=(
                "Compute summary statistics (counts, means, breakdowns) over "
                "a list of data rows. Provide the rows as a JSON array of objects."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "rows": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "Query result rows to analyse",
                    }
                },
                "required": ["rows"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "query_database":
        async with async_session_factory() as session:
            rows = await query_database(arguments["sql"], session)
        return [TextContent(type="text", text=json.dumps(rows, default=str))]

    if name == "analyse_results":
        stats = analyse_results(arguments["rows"])
        return [TextContent(type="text", text=json.dumps(stats, default=str))]

    raise ValueError(f"Unknown tool: {name}")


def main():
    asyncio.run(_run())


async def _run():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream)


if __name__ == "__main__":
    main()
