from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
import httpx


class InferenceProvider(ABC):
    @abstractmethod
    async def discover(self) -> list[dict]: ...

    @abstractmethod
    async def stream_chat(self, model: str, messages: list[dict], options: dict) -> AsyncIterator[str]: ...


class OllamaProvider(InferenceProvider):
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    async def discover(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])

    async def stream_chat(self, model: str, messages: list[dict], options: dict) -> AsyncIterator[str]:
        timeout = httpx.Timeout(connect=10, read=None, write=30, pool=10)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/chat", json={"model": model, "messages": messages, "stream": True, "options": options}) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = __import__("json").loads(line)
                    content = data.get("message", {}).get("content", "")
                    if content:
                        yield content


def provider_for(provider: str, base_url: str) -> InferenceProvider:
    if provider == "ollama":
        return OllamaProvider(base_url)
    raise ValueError(f"Provider '{provider}' is not implemented")
