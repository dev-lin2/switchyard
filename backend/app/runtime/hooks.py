"""Guardrails that run around every tool call. The agent cannot skip or choose them."""

import logging
from collections.abc import Awaitable, Callable

from app.tools.registry import Tool

log = logging.getLogger("agent.tools")


class ToolBlocked(Exception):
    """Raised by a before-hook to stop a tool call. The agent sees the message."""


BeforeHook = Callable[[Tool, dict, int], Awaitable[None]]
AfterHook = Callable[[Tool, dict, int, bool], Awaitable[None]]


async def block_high_risk(tool: Tool, arguments: dict, run_id: int) -> None:
    # Phase 4 replaces this with a pause for human approval.
    if tool.risk == "high":
        raise ToolBlocked("This action needs human approval, which is not available yet.")


async def audit(tool: Tool, arguments: dict, run_id: int, ok: bool) -> None:
    log.info("run=%s tool=%s risk=%s ok=%s", run_id, tool.name, tool.risk, ok)


BEFORE_TOOL: list[BeforeHook] = [block_high_risk]
AFTER_TOOL: list[AfterHook] = [audit]
