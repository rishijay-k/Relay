import time
from uuid import uuid4

import httpx

from gateway.schemas import (
    ChatChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    TokenUsage,
)
from providers.base import BaseProvider
from providers.errors import (
    TransientProviderError,
)


class OllamaProvider(BaseProvider):

    def __init__(
        self,
        model="qwen3:1.7b",
        base_url="http://127.0.0.1:11434",
    ):
        self.name = "Ollama"
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:

        payload = {
            "model": self.model,
            "messages": [
                message.model_dump()
                for message in request.messages
            ],
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }

        if self.model.startswith("qwen3:"):
            payload["think"] = False

        try:
            async with httpx.AsyncClient(
                timeout=120.0,
                trust_env=False,
            ) as client:
                result = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )

                result.raise_for_status()
                data = result.json()

        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise TransientProviderError(
                "Ollama connection could not be established"
            ) from exc

        except httpx.TimeoutException as exc:
            raise TimeoutError(
                "Ollama request timed out"
            ) from exc

        except (httpx.HTTPError, ValueError) as exc:
            raise ConnectionError(
                "Ollama request failed"
            ) from exc

        try:
            content = data["message"]["content"]
            prompt_tokens = int(data["prompt_eval_count"])
            completion_tokens = int(data["eval_count"])

            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty response")

            if min(prompt_tokens, completion_tokens) < 0:
                raise ValueError("Invalid token count")

        except (KeyError, TypeError, ValueError) as exc:
            raise ConnectionError(
                "Invalid Ollama response"
            ) from exc

        return ChatCompletionResponse(
            id=f"chatcmpl-{uuid4().hex}",
            created=int(time.time()),
            model=request.model,
            choices=[
                ChatChoice(
                    message=ChatMessage(
                        role="assistant",
                        content=content,
                    ),
                    finish_reason=(
                        "length"
                        if data.get("done_reason") == "length"
                        else "stop"
                    ),
                )
            ],
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=(
                    prompt_tokens + completion_tokens
                ),
            ),
        )
