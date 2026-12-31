"""Maps a provider type, as stored in the database, to its adapter."""

from app.core.errors import AppError
from app.core.security import decrypt
from app.providers.base import Provider
from app.providers.ollama import OllamaProvider

PROVIDERS: dict[str, type[Provider]] = {
    "ollama": OllamaProvider,
    # "openai": OpenAICompatibleProvider,   # vLLM, LiteLLM, OpenAI
    # "bedrock": BedrockProvider,
}


def build_provider(type_: str, base_url: str, api_key_encrypted: str | None) -> Provider:
    if type_ not in PROVIDERS:
        raise AppError(422, "unknown_provider", f"Provider type '{type_}' is not supported.")
    return PROVIDERS[type_](base_url, decrypt(api_key_encrypted) if api_key_encrypted else None)
