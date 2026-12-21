from pydantic import BaseModel, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class EndpointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = "ollama"
    base_url: str = Field(min_length=8, max_length=500)


class ModelUpdate(BaseModel):
    approved: bool


class ConversationCreate(BaseModel):
    title: str = "New conversation"
    model_id: int | None = None


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100000)
    model_id: int
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, gt=0, le=1)
    max_tokens: int = Field(default=2048, ge=1, le=32768)
    system_prompt: str | None = Field(default=None, max_length=20000)
