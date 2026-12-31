"""Two small read-only examples. Copy this pattern for your own tools."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.tools.registry import tool


class CurrentTimeArgs(BaseModel):
    timezone: str = Field("Asia/Singapore", description="IANA time zone name")


@tool("current_time", "Get the current date and time in a time zone.", CurrentTimeArgs)
async def current_time(args: CurrentTimeArgs) -> dict:
    return {"now": datetime.now(ZoneInfo(args.timezone)).isoformat(timespec="seconds")}


class UenArgs(BaseModel):
    uen: str = Field(description="Singapore Unique Entity Number")


_UEN = re.compile(r"\d{8}[A-Z]|(19|20)\d{7}[A-Z]|[TSR]\d{2}[A-Z]{2}\d{4}[A-Z]")


@tool("check_uen_format", "Check whether text has the format of a Singapore UEN. Does not look it up.", UenArgs)
async def check_uen_format(args: UenArgs) -> dict:
    uen = args.uen.strip().upper()
    return {"uen": uen, "valid_format": bool(_UEN.fullmatch(uen))}
