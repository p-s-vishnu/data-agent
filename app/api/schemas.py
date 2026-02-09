from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str = Field(default="default")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "message": "What are the top 5 products by revenue?",
                    "conversation_id": "session-1",
                }
            ]
        }
    }


class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    sql: str | None = None
