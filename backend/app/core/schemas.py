from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Id = Annotated[int, Field(ge=1, le=2_147_483_647)]  # The database cannot look up anything larger.


class Out(BaseModel):
    """Base for responses built from a database row."""

    model_config = ConfigDict(from_attributes=True)
