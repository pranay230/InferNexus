from pydantic import BaseModel, EmailStr, Field, field_validator
from urllib.parse import urlsplit


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class EndpointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = "ollama"
    base_url: str = Field(min_length=8, max_length=500)

    @field_validator("provider")
    @classmethod
    def supported_provider(cls, value: str) -> str:
        if value not in {"ollama", "vllm", "sglang"}:
            raise ValueError("Provider must be ollama, vllm, or sglang")
        return value

    @field_validator("base_url")
    @classmethod
    def valid_provider_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            raise ValueError("Endpoint URL must be an HTTP(S) URL without embedded credentials")
        return value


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
