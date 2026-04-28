from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence
from uuid import uuid4

from .base import AgentContext, AgentResult, LocalTool
from .config import CONFIG, ENGINE, DEFAULT_BASE_URL, DEFAULT_MODEL, configure


@dataclass
class CodeAgent:
    model: str = DEFAULT_MODEL
    api_key_env: str = "DASHSCOPE_API_KEY"
    base_url: str = DEFAULT_BASE_URL
    small_fast_model: str | None = None
    env: Mapping[str, str] = field(default_factory=dict)

    def configure(self) -> dict:
        return configure(
            model=self.model,
            api_key_env=self.api_key_env,
            base_url=self.base_url,
            small_fast_model=self.small_fast_model,
            env=self.env,
        )

    def ask(
        self,
        prompt: str,
        cwd: str | os.PathLike[str] | None = None,
        timeout: int | None = None,
        args: Sequence[str] = (),
    ) -> str:
        self.configure()
        return _run_prompt(prompt, cwd=cwd, timeout=timeout, args=args)


@dataclass
class FreeecodeAgent:
    name: str = "freeecode"
    system_prompt: str = ""
    tools: Sequence[LocalTool] = ()
    cwd: str | os.PathLike[str] | None = None
    session_id: str = field(default_factory=lambda: str(uuid4()))
    permission_mode: str = "default"
    code_agent: CodeAgent = field(default_factory=CodeAgent)
    _session_started: bool = field(default=False, init=False, repr=False)

    def run(
        self,
        input: str,
        context: AgentContext | None = None,
        timeout: int | None = None,
        new: bool = False,
    ) -> AgentResult:
        if new:
            self.session_id = str(uuid4())
            self._session_started = False
        context = context or AgentContext(cwd=self.cwd)
        cwd = context.cwd or self.cwd
        prompt = self._build_prompt(input, context)
        args = ["--permission-mode", self.permission_mode, *self._session_args()]
        if self.system_prompt:
            args.extend(["--append-system-prompt", self.system_prompt])
        output = self.code_agent.ask(prompt, cwd=cwd, timeout=timeout, args=args)
        self._session_started = True
        return AgentResult(
            output=output,
            raw=output,
            agent_name=self.name,
            context=context,
        )

    def context_usage(
        self,
        context: AgentContext | None = None,
        timeout: int | None = None,
    ) -> str:
        context = context or AgentContext(cwd=self.cwd)
        output = self.code_agent.ask(
            "/context",
            cwd=context.cwd or self.cwd,
            timeout=timeout,
            args=self._session_args(),
        )
        self._session_started = True
        return output

    def _session_args(self) -> list[str]:
        return ["--resume" if self._session_started else "--session-id", self.session_id]

    def _build_prompt(self, input: str, context: AgentContext) -> str:
        parts = []
        if context.notes:
            parts.append(f"Context notes:\n{context.notes}")
        if context.metadata:
            metadata = "\n".join(f"- {key}: {value}" for key, value in context.metadata.items())
            parts.append(f"Context metadata:\n{metadata}")
        if self.tools:
            tools = "\n".join(
                f"- {tool.name}: {tool.description}\n  Command: {tool.command}"
                for tool in self.tools
            )
            parts.append(
                "Additional local tools available in this project. Use Claude Code's Bash tool to call them when useful:\n"
                + tools
            )
        parts.append(input)
        return "\n\n".join(parts)


def ask(
    prompt: str,
    cwd: str | os.PathLike[str] | None = None,
    timeout: int | None = None,
) -> str:
    if not CONFIG.exists():
        configure()
    return _run_prompt(prompt, cwd=cwd, timeout=timeout)


def context_usage(
    cwd: str | os.PathLike[str] | None = None,
    timeout: int | None = None,
) -> str:
    if not CONFIG.exists():
        configure()
    return _run_prompt("/context", cwd=cwd, timeout=timeout)


def open_cli(
    cwd: str | os.PathLike[str] | None = None,
    args: Sequence[str] = (),
) -> int:
    if not CONFIG.exists():
        configure()
    command = ["node", str(ENGINE / "scripts" / "run-local.mjs"), *args]
    return subprocess.call(
        command,
        cwd=str(Path(cwd).resolve() if cwd else Path.cwd()),
    )


def _run_prompt(
    prompt: str,
    cwd: str | os.PathLike[str] | None = None,
    timeout: int | None = None,
    args: Sequence[str] = (),
) -> str:
    command = ["node", str(ENGINE / "scripts" / "run-local.mjs"), *args, "-p", prompt]
    result = subprocess.run(
        command,
        cwd=str(Path(cwd).resolve() if cwd else Path.cwd()),
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip())
    return result.stdout.strip()
