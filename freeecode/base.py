from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Protocol


@dataclass
class AgentContext:
    cwd: str | Path | None = None
    notes: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass
class AgentResult:
    output: str
    raw: str
    agent_name: str
    context: AgentContext


@dataclass(frozen=True)
class LocalTool:
    name: str
    description: str
    command: str


class Agent(Protocol):
    name: str
    system_prompt: str

    def run(
        self,
        input: str,
        context: AgentContext | None = None,
        timeout: int | None = None,
        new: bool = False,
    ) -> AgentResult:
        ...
