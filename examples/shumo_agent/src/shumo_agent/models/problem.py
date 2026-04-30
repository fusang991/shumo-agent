from __future__ import annotations

from pydantic import BaseModel, Field


class SubProblem(BaseModel):
    problem_id: str
    title: str
    description: str


class AttachmentNote(BaseModel):
    attachment_id: str
    description: str


class ParsedProblem(BaseModel):
    title: str
    background: str
    subproblems: list[SubProblem] = Field(default_factory=list)
    attachments: list[AttachmentNote] = Field(default_factory=list)
    output_requirements: list[str] = Field(default_factory=list)
    phase_one_problem_ids: list[str] = Field(default_factory=list)
    phase_one_subproblems: list[SubProblem] = Field(default_factory=list)
