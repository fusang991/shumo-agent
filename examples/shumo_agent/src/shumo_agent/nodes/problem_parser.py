from __future__ import annotations

from shumo_agent.graph.state import AgentState
from shumo_agent.services.file_io import read_text
from shumo_agent.services.llm_service import get_llm_service
from shumo_agent.services.prompt_loader import load_prompt


def problem_parser(state: AgentState) -> dict:
    prompt = load_prompt("problem_parser.md")
    markdown = read_text(state["problem_md_path"])
    llm = get_llm_service()
    parsed = llm.parse_problem(markdown, prompt)
    return {
        "parsed_problem": parsed,
        "run_status": "problem_parsed",
        "errors": state["errors"] + llm.fallbacks,
    }
