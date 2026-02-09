"""LangGraph node functions for the data analysis agent."""

import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agent.state import AgentState
from app.tools.analysis_tool import analyse_results
from app.tools.sql_tool import query_database

DB_SCHEMA = """
Tables in the e-commerce database:

customers (id, name, email, segment, region, created_at)
  - segment: 'enterprise' | 'mid-market' | 'startup' | 'consumer'
  - region: 'Europe' | 'North America' | 'Asia Pacific'

products (id, name, category, price)
  - category: 'Software' | 'Infrastructure' | 'Compute' | 'DevOps'

orders (id, customer_id, product_id, quantity, total_amount, ordered_at)
  - Foreign keys: customer_id -> customers.id, product_id -> products.id
  - Date range: January 2025 to June 2025
"""


async def router_node(state: AgentState, llm) -> dict:
    """Classify the user's intent to determine the next step."""
    last_message = state["messages"][-1].content

    has_results = bool(state.get("query_results"))

    response = await llm.ainvoke([
        SystemMessage(content=(
            "You are an intent classifier. Respond with exactly one word.\n"
            "If the user is asking a question about data, metrics, or numbers: 'data_question'\n"
            "If the user is asking a follow-up about previously shown results: 'follow_up'\n"
            "Otherwise: 'general'"
        )),
        HumanMessage(content=(
            f"Previous results available: {has_results}\n"
            f"User message: {last_message}"
        )),
    ])

    intent = response.content.strip().lower().replace("'", "").replace('"', "")
    if intent not in ("data_question", "follow_up", "general"):
        intent = "data_question" if "?" in last_message else "general"

    return {"intent": intent}


async def sql_generator_node(state: AgentState, llm) -> dict:
    """Generate a SQL query from the user's natural language question."""
    last_message = state["messages"][-1].content

    response = await llm.ainvoke([
        SystemMessage(content=(
            "You are a PostgreSQL expert. Generate a single SELECT query to "
            "answer the user's question. Use the schema below.\n\n"
            "Rules:\n"
            "- Only SELECT statements, never modify data\n"
            "- Use explicit JOIN syntax\n"
            "- Include ORDER BY where it makes sense\n"
            "- Alias columns clearly\n"
            "- Do not add LIMIT (it is added automatically)\n"
            "- Return ONLY the SQL, no explanation\n\n"
            f"{DB_SCHEMA}"
        )),
        HumanMessage(content=last_message),
    ])

    sql = response.content.strip()
    # Strip markdown code fences if present
    if sql.startswith("```"):
        lines = sql.split("\n")
        sql = "\n".join(lines[1:-1])

    return {"sql": sql}


async def query_executor_node(state: AgentState, db_session, redis_client) -> dict:
    """Execute the generated SQL and return the results."""
    sql = state["sql"]
    try:
        rows = await query_database(sql, db_session, redis_client)
        return {"query_results": rows}
    except (ValueError, Exception) as exc:
        return {
            "query_results": [],
            "messages": [AIMessage(content=f"Query failed: {exc}")],
        }


async def analyst_node(state: AgentState, llm) -> dict:
    """Analyse query results and produce a human-readable insight."""
    rows = state.get("query_results", [])

    if not rows:
        return {"analysis": "No results were returned from the query."}

    stats = analyse_results(rows)

    response = await llm.ainvoke([
        SystemMessage(content=(
            "You are a data analyst. Summarise the query results and "
            "statistics below into clear, actionable insights. "
            "Highlight key trends, outliers, and recommendations. "
            "Be concise — use bullet points where helpful."
        )),
        HumanMessage(content=(
            f"SQL: {state.get('sql', 'N/A')}\n\n"
            f"Row count: {len(rows)}\n\n"
            f"Sample rows (first 5):\n{json.dumps(rows[:5], default=str, indent=2)}\n\n"
            f"Statistics:\n{json.dumps(stats, default=str, indent=2)}"
        )),
    ])

    return {"analysis": response.content}


async def responder_node(state: AgentState, llm) -> dict:
    """Format the final response for the user."""
    intent = state.get("intent", "general")

    if intent == "general":
        response = await llm.ainvoke([
            SystemMessage(content=(
                "You are a helpful data assistant for an e-commerce database. "
                "Answer the user's question. If they seem to want data, suggest "
                "they ask a specific data question."
            )),
            *state["messages"],
        ])
        return {"messages": [AIMessage(content=response.content)]}

    # For data_question and follow_up intents
    analysis = state.get("analysis", "")
    sql = state.get("sql", "")

    parts = []
    if analysis:
        parts.append(analysis)
    if sql:
        parts.append(f"\n**SQL used:**\n```sql\n{sql}\n```")

    return {"messages": [AIMessage(content="\n".join(parts))]}
