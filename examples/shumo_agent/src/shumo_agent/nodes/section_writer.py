from __future__ import annotations

from shumo_agent.graph.state import AgentState
from shumo_agent.services.file_io import write_text
from shumo_agent.services.json_io import read_json
from shumo_agent.services.llm_service import LocalLLMService, get_llm_service
from shumo_agent.services.prompt_loader import load_prompt

MAX_SECTION_CHARS = 4000


def _sanitize_section_content(filename: str, content: str) -> str:
    cleaned = content.strip().replace("\r\n", "\n")
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```tex").removeprefix("```latex").removeprefix("```").strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()
    if filename == "keywords.tex":
        cleaned = LocalLLMService._latex_escape(cleaned)
    if len(cleaned) > MAX_SECTION_CHARS:
        cleaned = cleaned[:MAX_SECTION_CHARS].rstrip()
    return cleaned


def section_writer(state: AgentState) -> dict:
    prompt = load_prompt("section_writer.md")
    results_payload = read_json(state["results_json_path"])
    llm = get_llm_service()
    payload = llm.build_sections(state["parsed_problem"], state["task_plan"], results_payload, prompt)
    for filename, content in payload.sections.items():
        if filename not in state["section_paths"]:
            continue
        safe_content = _sanitize_section_content(filename, content)
        if not safe_content:
            continue
        write_text(state["section_paths"][filename], safe_content)
    return {
        "run_status": "sections_written",
        "errors": state["errors"] + llm.fallbacks,
    }
