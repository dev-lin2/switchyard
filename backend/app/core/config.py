"""Deployment settings, read from environment variables.

Anything an admin should change at run time belongs in modules/settings instead.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    encryption_key: str  # Fernet key. Encrypts provider API keys in the database.
    cookie_secure: bool = False  # Set to true once the UI is served over HTTPS.
    session_hours: int = 12

    admin_email: str = ""
    admin_password: str = ""

    ollama_base_url: str = "http://host.docker.internal:11434"
    ocr_model: str = "glm-ocr"
    chat_model: str = ""

    host_metrics_token: str = ""
    static_dir: str = "static"
    guide_dir: str = "guide"
    worker_concurrency: int = 4


@lru_cache
def get_config() -> Config:
    return Config()
