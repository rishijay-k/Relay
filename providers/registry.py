from providers.mock import MockProvider
from providers.ollama import OllamaProvider

PROVIDERS = {
    "mock-openai": MockProvider(
        name="OpenAI",
        latency=0.05,
    ),
    "mock-anthropic": MockProvider(
        name="Anthropic",
        latency=0.08,
    ),
    "mock-local": MockProvider(
        name="Local",
        latency=0.10,
    ),
    "ollama-qwen3": OllamaProvider(
        model="qwen3:1.7b",
    ),
    "ollama-gemma3": OllamaProvider(
        model="gemma3:4b",
    ),
}


def get_provider(model: str):
    return PROVIDERS.get(model)
