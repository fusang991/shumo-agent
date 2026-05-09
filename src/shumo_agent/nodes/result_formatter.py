from __future__ import annotations

from shumo_agent.graph.state import AgentState
from shumo_agent.services.json_io import write_json


def result_formatter(state: AgentState) -> dict:
    payload = state["solver_artifacts"].raw_results
    write_json(state["results_json_path"], payload)
    return {"run_status": "results_formatted"}
