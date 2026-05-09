from __future__ import annotations

from pydantic import BaseModel, Field


class SectionPayload(BaseModel):
    sections: dict[str, str] = Field(default_factory=dict)
