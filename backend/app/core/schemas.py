from pydantic import BaseModel, ConfigDict


class Out(BaseModel):
    """Base for responses built from a database row."""

    model_config = ConfigDict(from_attributes=True)
