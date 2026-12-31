"""The agent loop: ask the model, run the tools it picks, repeat until it answers."""

import json
from collections.abc import Awaitable, Callable

from pydantic import ValidationError

import app.tools  # noqa: F401  Registers all tools.
from app.core.errors import AppError
from app.modules.endpoints import service
from app.providers.base import Message, ToolCall
from app.runtime.hooks import AFTER_TOOL, BEFORE_TOOL, ToolBlocked
from app.tools.registry import TOOLS

MAX_TOOL_OUTPUT = 20_000
SaveStep = Callable[[str, dict], Awaitable[None]]


async def run_agent(
    target: service.Target,
    instructions: str,
    tool_names: list[str],
    max_steps: int,
    task: str,
    run_id: int,
    save_step: SaveStep,
) -> str:
    allowed = {name: TOOLS[name] for name in tool_names if name in TOOLS}
    schemas = [t.schema() for t in allowed.values()]
    messages = [Message("system", instructions), Message("user", task)]

    for _ in range(max_steps):
        reply = await service.chat(target, messages, "agent", schemas or None)
        calls = [{"tool": c.name, "arguments": c.arguments} for c in reply.tool_calls]
        await save_step("model", {"text": reply.text, "tool_calls": calls})
        if reply.truncated:
            raise AppError(500, "answer_cut_off", "The model hit its output limit. Raise 'Max output tokens'.")
        if not reply.tool_calls:
            return reply.text
        messages.append(Message("assistant", reply.text, tool_calls=reply.tool_calls))
        for call in reply.tool_calls:
            ok, output = await _run_tool(allowed, call, run_id)
            await save_step("tool", {"tool": call.name, "ok": ok, "output": output})
            messages.append(Message("tool", output, tool_name=call.name))
    raise AppError(500, "step_limit", f"The agent did not finish within {max_steps} steps.")


async def _run_tool(allowed: dict, call: ToolCall, run_id: int) -> tuple[bool, str]:
    """Problems go back to the model as text, so it can correct itself."""
    tool = allowed.get(call.name)
    if tool is None:
        return False, f"Error: '{call.name}' is not one of your tools."
    ok = False
    try:
        for before in BEFORE_TOOL:
            await before(tool, call.arguments, run_id)
        result = await tool.run(tool.args.model_validate(call.arguments))
        ok, output = True, json.dumps(result, ensure_ascii=False, default=str)
    except ToolBlocked as exc:
        output = f"Blocked: {exc}"
    except ValidationError as exc:
        output = f"Error: wrong arguments. {exc.errors(include_url=False, include_input=False, include_context=False)}"
    except Exception as exc:
        output = f"Error: {type(exc).__name__}: {exc}"
    for after in AFTER_TOOL:
        await after(tool, call.arguments, run_id, ok)
    return ok, output[:MAX_TOOL_OUTPUT]
