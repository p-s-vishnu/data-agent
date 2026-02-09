"""LangGraph workflow definition for the data analysis agent."""

from functools import partial

from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agent.nodes import (
    analyst_node,
    query_executor_node,
    responder_node,
    router_node,
    sql_generator_node,
)
from app.agent.state import AgentState
from app.config import settings


def _route_by_intent(state: AgentState) -> str:
    intent = state.get("intent", "general")
    if intent == "data_question":
        return "sql_generator"
    if intent == "follow_up":
        return "analyst"
    return "responder"


def build_graph(db_session, redis_client) -> StateGraph:
    """Compile the agent workflow graph.

    The LLM talks to the LiteLLM proxy via an OpenAI-compatible client,
    making the entire pipeline provider-agnostic.
    """
    llm = ChatOpenAI(
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_master_key,
        model=settings.litellm_model,
        temperature=0,
    )

    graph = StateGraph(AgentState)

    # Register nodes with dependencies injected
    graph.add_node("router", partial(router_node, llm=llm))
    graph.add_node("sql_generator", partial(sql_generator_node, llm=llm))
    graph.add_node(
        "query_executor",
        partial(query_executor_node, db_session=db_session, redis_client=redis_client),
    )
    graph.add_node("analyst", partial(analyst_node, llm=llm))
    graph.add_node("responder", partial(responder_node, llm=llm))

    # Edges
    graph.set_entry_point("router")
    graph.add_conditional_edges("router", _route_by_intent)
    graph.add_edge("sql_generator", "query_executor")
    graph.add_edge("query_executor", "analyst")
    graph.add_edge("analyst", "responder")
    graph.add_edge("responder", END)

    return graph.compile()
