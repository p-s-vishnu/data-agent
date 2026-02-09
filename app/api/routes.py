"""FastAPI route definitions for the data analysis agent."""

import json

from fastapi import APIRouter, Depends
from langchain_core.messages import AIMessage, HumanMessage
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import build_graph
from app.api.schemas import ChatRequest, ChatResponse
from app.dependencies import get_db_session, get_redis
from app.memory.redis_store import (
    clear_conversation,
    load_conversation,
    save_conversation,
)

router = APIRouter(prefix="/api")


def _serialise_messages(messages: list) -> list[dict]:
    """Convert LangChain messages to dicts for Redis storage."""
    return [
        {"role": "human" if isinstance(m, HumanMessage) else "ai", "content": m.content}
        for m in messages
    ]


def _deserialise_messages(data: list[dict]) -> list:
    """Convert stored dicts back to LangChain messages."""
    mapping = {"human": HumanMessage, "ai": AIMessage}
    return [mapping[m["role"]](content=m["content"]) for m in data]


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db_session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis),
):
    # Load conversation history
    history_data = await load_conversation(redis_client, request.conversation_id)
    history = _deserialise_messages(history_data)

    # Build and invoke the agent graph
    agent = build_graph(db_session, redis_client)
    result = await agent.ainvoke({
        "messages": history + [HumanMessage(content=request.message)],
        "intent": "",
        "sql": "",
        "query_results": [],
        "analysis": "",
        "conversation_id": request.conversation_id,
    })

    # Persist updated conversation
    all_messages = result["messages"]
    await save_conversation(
        redis_client,
        request.conversation_id,
        _serialise_messages(all_messages),
    )

    # Extract the last AI message
    ai_response = next(
        (m.content for m in reversed(all_messages) if isinstance(m, AIMessage)),
        "I could not generate a response.",
    )

    return ChatResponse(
        response=ai_response,
        conversation_id=request.conversation_id,
        sql=result.get("sql") or None,
    )


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    db_session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis),
):
    """Stream the agent response as Server-Sent Events."""

    async def event_generator():
        history_data = await load_conversation(redis_client, request.conversation_id)
        history = _deserialise_messages(history_data)

        agent = build_graph(db_session, redis_client)

        async for event in agent.astream_events(
            {
                "messages": history + [HumanMessage(content=request.message)],
                "intent": "",
                "sql": "",
                "query_results": [],
                "analysis": "",
                "conversation_id": request.conversation_id,
            },
            version="v2",
        ):
            if event["event"] == "on_chat_model_stream":
                chunk = event["data"]["chunk"]
                if chunk.content:
                    yield {"data": json.dumps({"token": chunk.content})}

    return EventSourceResponse(event_generator())


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    redis_client=Depends(get_redis),
):
    history = await load_conversation(redis_client, conversation_id)
    return {"conversation_id": conversation_id, "messages": history}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    redis_client=Depends(get_redis),
):
    await clear_conversation(redis_client, conversation_id)
    return {"status": "cleared", "conversation_id": conversation_id}
