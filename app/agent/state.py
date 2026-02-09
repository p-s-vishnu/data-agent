from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    intent: str  # "data_question" | "follow_up" | "general"
    sql: str
    query_results: list[dict]
    analysis: str
    conversation_id: str
