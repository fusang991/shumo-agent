from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SolverArtifacts(BaseModel):
    script_path: str
    command: list[str] = Field(default_factory=list)
    log_path: str
    figure_paths: list[str] = Field(default_factory=list)
    table_paths: list[str] = Field(default_factory=list)
    raw_results: dict[str, Any] = Field(default_factory=dict)


class CompileArtifacts(BaseModel):
    pdf_path: str
    log_path: str
    success: bool
    error_summary: str | None = None
