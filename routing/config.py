FALLBACK_CHAINS = {
    "relay-auto": (
        "mock-openai",
        "mock-anthropic",
        "mock-local",
    ),
    "relay-local": (
        "ollama-qwen3",
        "ollama-gemma3",
    ),
}

PROVIDER_TIMEOUT_SECONDS = 2.0
TOTAL_ROUTING_TIMEOUT_SECONDS = 5.0

MODEL_TIMEOUTS = {
    "ollama-qwen3": 120.0,
    "ollama-gemma3": 120.0,
}

ROUTING_TIMEOUTS = {
    "relay-local": 240.0,
}
