"""Imports every table so Alembic and the app see the full schema."""

from app.modules.agents.models import Agent, Run, RunStep
from app.modules.auth.models import ApiKey, Session, User
from app.modules.chat.models import ChatMessage, Conversation
from app.modules.endpoints.models import Endpoint, Model, Provider, RequestLog
from app.modules.settings.models import AppSetting

__all__ = [
    "Agent",
    "ApiKey",
    "AppSetting",
    "ChatMessage",
    "Conversation",
    "Endpoint",
    "Model",
    "Provider",
    "RequestLog",
    "Run",
    "RunStep",
    "Session",
    "User",
]
