from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
import json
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
                    data = json.loads(line)
                    content = data.get("message", {}).get("content", "")
                    if content:
                        yield content


class OpenAICompatibleProvider(InferenceProvider):
    """Adapter for local runtimes that expose the OpenAI-compatible v1 API."""

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        if self.base_url.endswith("/v1"):
            self.api_root = self.base_url
        else:
            self.api_root = f"{self.base_url}/v1"

    async def discover(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(f"{self.api_root}/models")
            response.raise_for_status()
            return response.json().get("data", [])

    async def stream_chat(self, model: str, messages: list[dict], options: dict) -> AsyncIterator[str]:
        timeout = httpx.Timeout(connect=10, read=None, write=30, pool=10)
        request = {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": options.get("temperature", 0.7),
            "top_p": options.get("top_p", 0.9),
            "max_tokens": options.get("max_tokens", 2048),
        }
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{self.api_root}/chat/completions", json=request) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    data = json.loads(payload)
                    choices = data.get("choices") or []
                    if not choices:
                        continue
                    content = (choices[0].get("delta") or {}).get("content")
                    if isinstance(content, str) and content:
                        yield content


def provider_for(provider: str, base_url: str) -> InferenceProvider:
    if provider == "ollama":
        return OllamaProvider(base_url)
    if provider in {"vllm", "sglang"}:
        return OpenAICompatibleProvider(base_url)
    raise ValueError(f"Provider '{provider}' is not implemented")
