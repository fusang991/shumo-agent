from __future__ import annotations

from pathlib import Path

from shumo_agent.graph.state import AgentState
from shumo_agent.services.llm_service import get_llm_service
from shumo_agent.services.prompt_loader import load_prompt


def task_planner(state: AgentState) -> dict:
    attachments_dir = Path(state["attachments_dir"])
    attachment_files = sorted(path.name for path in attachments_dir.glob("*") if path.is_file())
    prompt = load_prompt("task_planner.md")
    llm = get_llm_service()
    task_plan = llm.build_task_plan(state["parsed_problem"], attachment_files, prompt)
    return {
        "task_plan": task_plan,
        "run_status": "task_planned",
        "errors": state["errors"] + llm.fallbacks,
    }
