import asyncio
import time
from uuid import uuid4

from gateway.schemas import (
    ChatChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    TokenUsage,
)
from providers.base import BaseProvider


class MockProvider(BaseProvider):

    def __init__(
        self,
        name: str,
        latency: float = 0.05,
    ):
        self.name = name
        self.latency = latency
        self.available = True

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:

        if not self.available:
            raise ConnectionError(
                f"Provider {self.name} unavailable"
            )

        await asyncio.sleep(self.latency)

        prompt = request.messages[-1].content

        content = (
            f"Simulated response from {self.name}: {prompt}"
        )

        prompt_tokens = sum(
            len(message.content.split())
            for message in request.messages
        )

        words = content.split()
        truncated = len(words) > request.max_tokens
        words = words[:request.max_tokens]

        content = " ".join(words)
        completion_tokens = len(words)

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
                        "length" if truncated else "stop"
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
