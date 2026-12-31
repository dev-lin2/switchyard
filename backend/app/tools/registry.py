"""Actions an agent may take. Importing a module in app/tools registers its tools."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    risk: Literal["low", "high"]
    run: Callable[[BaseModel], Awaitable[object]]

    def schema(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args.model_json_schema(),
        }


TOOLS: dict[str, Tool] = {}


def tool(name: str, description: str, args: type[BaseModel], risk: Literal["low", "high"] = "low"):
    """Use risk="high" for anything that changes, sends or deletes data."""

    def register(fn):
        if name in TOOLS:
            raise ValueError(f"Tool '{name}' is registered twice")
        TOOLS[name] = Tool(name, description, args, risk, fn)
        return fn

    return register
