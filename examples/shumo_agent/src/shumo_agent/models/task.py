from __future__ import annotations

from pydantic import BaseModel, Field

DEFAULT_SOLVER_STRATEGY = "baseline_sic_joint_n_d_hybrid_period"


class TaskStep(BaseModel):
    order: int
    description: str
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)


class TaskPlan(BaseModel):
    objective: str
    solver_strategy: str = DEFAULT_SOLVER_STRATEGY
    covered_problem_ids: list[str] = Field(default_factory=list)
    method_by_problem: dict[str, str] = Field(default_factory=dict)
    input_files: list[str] = Field(default_factory=list)
    steps: list[TaskStep] = Field(default_factory=list)
    expected_outputs: list[str] = Field(default_factory=list)
