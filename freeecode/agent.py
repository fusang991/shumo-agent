from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from .base import AgentContext, AgentResult, CliTool, LocalTool, ProjectTool
from .config import CONFIG, ENGINE, DEFAULT_BASE_URL, DEFAULT_MODEL, configure
from .skills import SkillConfig, sync_project_skills


NATIVE_TOOL_MODES: dict[str, list[str] | None] = {
    "all": None,
    "bare": ["Bash", "Read", "Edit"],
    "code": ["Bash", "Read", "Edit", "Write", "Glob", "Grep"],
    "read_only": ["Read", "Glob", "Grep"],
    "none": [],
}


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
    tools: Mapping[str, object] | Sequence[LocalTool | ProjectTool] = field(
        default_factory=lambda: {"native": ["all"]}
    )
    cwd: str | os.PathLike[str] | None = None
    skills: SkillConfig = "auto"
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
        self._sync_skills(cwd)
        prompt = self._build_prompt(input, context)
        args = [
            *self._native_tool_args(),
            "--permission-mode",
            self.permission_mode,
            *self._session_args(),
        ]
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
        self._sync_skills(context.cwd or self.cwd)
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

    def _sync_skills(self, cwd: str | os.PathLike[str] | None) -> None:
        sync_project_skills(Path(cwd).resolve() if cwd else Path.cwd(), self.skills)

    def _native_tool_args(self) -> list[str]:
        native = self._tools_mapping().get("native", ["all"])
        if native is None:
            native_values = ["all"]
        elif isinstance(native, str):
            native_values = [native]
        elif isinstance(native, Sequence):
            native_values = [str(item) for item in native]
        else:
            raise TypeError("tools['native'] must be a string or sequence of strings")

        if not native_values:
            return ["--tools", ""]
        if len(native_values) == 1:
            mode = native_values[0]
            if mode in NATIVE_TOOL_MODES:
                tool_names = NATIVE_TOOL_MODES[mode]
                if tool_names is None:
                    return []
                if mode == "bare":
                    return ["--bare"]
                return ["--tools", *tool_names] if tool_names else ["--tools", ""]
        return ["--tools", *native_values]

    def _tools_mapping(self) -> Mapping[str, object]:
        if isinstance(self.tools, Mapping):
            return self.tools
        return {"native": ["all"], "project": self.tools}

    def _build_prompt(self, input: str, context: AgentContext) -> str:
        parts = []
        if context.notes:
            parts.append(f"Context notes:\n{context.notes}")
        if context.metadata:
            metadata = "\n".join(f"- {key}: {value}" for key, value in context.metadata.items())
            parts.append(f"Context metadata:\n{metadata}")
        tool_text = self._render_tool_hints()
        if tool_text:
            parts.append(tool_text)
        parts.append(input)
        return "\n\n".join(parts)

    def _render_tool_hints(self) -> str:
        tool_config = self._tools_mapping()
        sections = []
        cli_tools = self._typed_tools(tool_config.get("cli", ()), CliTool, "cli")
        project_tools = self._typed_tools(
            tool_config.get("project", ()),
            (ProjectTool, LocalTool),
            "project",
        )
        if cli_tools:
            sections.append(
                "CLI tools available on PATH. Use Claude Code's Bash tool to call them when useful:\n"
                + "\n".join(self._render_cli_tool(tool) for tool in cli_tools)
            )
        if project_tools:
            sections.append(
                "Project tools available in this repository. Use Claude Code's Bash tool to run their commands when useful:\n"
                + "\n".join(self._render_project_tool(tool) for tool in project_tools)
            )
        return "\n\n".join(sections)

    @staticmethod
    def _typed_tools(tools: object, expected_type: object, section: str) -> list:
        if tools is None:
            return []
        if isinstance(tools, (str, bytes)) or not isinstance(tools, Sequence):
            raise TypeError(f"tools['{section}'] must be a sequence")
        for tool in tools:
            if not isinstance(tool, expected_type):
                raise TypeError(f"tools['{section}'] contains an unsupported tool: {tool!r}")
        return list(tools)

    @staticmethod
    def _render_cli_tool(tool: CliTool) -> str:
        lines = [f"- {tool.name}: {tool.description}"]
        if tool.examples:
            lines.append("  Examples:")
            lines.extend(f"  - {example}" for example in tool.examples)
        return "\n".join(lines)

    @staticmethod
    def _render_project_tool(tool: ProjectTool) -> str:
        lines = [f"- {tool.name}: {tool.description}", f"  Command: {tool.command}"]
        if tool.cwd:
            lines.append(f"  Cwd: {tool.cwd}")
        if tool.when:
            lines.append(f"  Use when: {tool.when}")
        if tool.function_catalog:
            lines.append(
                f"  Function catalog: {tool.function_catalog} "
                "(read this file before choosing a subfunction or arguments)."
            )
        if tool.examples:
            lines.append("  Examples:")
            lines.extend(f"  - {example}" for example in tool.examples)
        return "\n".join(lines)


def ask(
    prompt: str,
    cwd: str | os.PathLike[str] | None = None,
    timeout: int | None = None,
    skills: SkillConfig = "auto",
) -> str:
    if not CONFIG.exists():
        configure()
    sync_project_skills(Path(cwd).resolve() if cwd else Path.cwd(), skills)
    return _run_prompt(prompt, cwd=cwd, timeout=timeout)


def context_usage(
    cwd: str | os.PathLike[str] | None = None,
    timeout: int | None = None,
    skills: SkillConfig = "auto",
) -> str:
    if not CONFIG.exists():
        configure()
    sync_project_skills(Path(cwd).resolve() if cwd else Path.cwd(), skills)
    return _run_prompt("/context", cwd=cwd, timeout=timeout)


def open_cli(
    cwd: str | os.PathLike[str] | None = None,
    args: Sequence[str] = (),
    skills: SkillConfig = "auto",
) -> int:
    if not CONFIG.exists():
        configure()
    sync_project_skills(Path(cwd).resolve() if cwd else Path.cwd(), skills)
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
