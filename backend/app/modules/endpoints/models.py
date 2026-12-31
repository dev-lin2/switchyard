from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, now


class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    type: Mapped[str] = mapped_column(String(30))
    base_url: Mapped[str] = mapped_column(String(500))
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=True)

    @property
    def has_api_key(self) -> bool:
        return self.api_key_encrypted is not None


class Model(Base):
    __tablename__ = "models"
    __table_args__ = (UniqueConstraint("provider_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(200))
    num_ctx: Mapped[int] = mapped_column(default=8192)
    num_predict: Mapped[int] = mapped_column(default=2048)
    temperature: Mapped[float | None]
    keep_alive: Mapped[str] = mapped_column(String(20), default="5m")
    timeout_s: Mapped[int] = mapped_column(default=120)
    max_concurrent: Mapped[int] = mapped_column(default=1)
    enabled: Mapped[bool] = mapped_column(default=True)
    provider: Mapped[Provider] = relationship(lazy="joined")

    @property
    def available(self) -> bool:
        return self.enabled and self.provider.enabled


class Endpoint(Base):
    """Which model answers each task."""

    __tablename__ = "endpoints"
    task: Mapped[str] = mapped_column(String(30), primary_key=True)
    model_id: Mapped[int | None] = mapped_column(ForeignKey("models.id", ondelete="RESTRICT"))
    prompt: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(default=True)


class RequestLog(Base):
    """Metadata only. Never store prompts, images or answers here."""

    __tablename__ = "request_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    source: Mapped[str] = mapped_column(String(120))  # API key name, "chat", "image_to_text" or "agent"
    task: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(50))  # ok | an error code
    duration_ms: Mapped[int]
    prompt_tokens: Mapped[int] = mapped_column(default=0)
    completion_tokens: Mapped[int] = mapped_column(default=0)


IS_PROBLEM = RequestLog.status.not_in(("ok", "cancelled"))
