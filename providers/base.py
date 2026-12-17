from abc import ABC, abstractmethod

from gateway.schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)


class BaseProvider(ABC):

    @abstractmethod
    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        raise NotImplementedError
