from __future__ import annotations

import argparse
import json
from pathlib import Path

from shumo_agent.models import DEFAULT_SOLVER_STRATEGY


def build_payload(problem_root: Path) -> dict:
    attachments = sorted(path.name for path in (problem_root / "附件").glob("*.xlsx"))
    outputs_dir = problem_root / "outputs"
    return {
        "problem_id": "2025-B",
        "status": "placeholder_solver_completed",
        "summary": {
            "solver_strategy": DEFAULT_SOLVER_STRATEGY,
            "estimated_thickness_um": "101.25",
            "estimated_refractive_index": "待估计",
            "reliability_note": "占位结果，表示后续需要替换为真实光谱算法。",
        },
        "attachment_files": attachments,
        "figures": [],
        "tables": [],
        "logs": [str(outputs_dir / "logs" / "solver.log")],
        "subproblems": [
            {
                "problem_id": "1",
                "status": "placeholder",
                "model_note": "单次反射透射干涉模型已占位。",
            },
            {
                "problem_id": "2",
                "status": "placeholder",
                "algorithm_note": "厚度计算算法与可靠性分析已占位。",
            },
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--problem-root", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--log-path", required=True)
    args = parser.parse_args()

    problem_root = Path(args.problem_root)
    output_json = Path(args.output_json)
    log_path = Path(args.log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_payload(problem_root)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log_path.write_text("placeholder solver completed\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
