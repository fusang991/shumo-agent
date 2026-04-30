import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from shumo_agent.nodes.load_context import load_context
from shumo_agent.runner import build_initial_state


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_runner(extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "shumo_agent.runner", "--year", "2025", "--problem", "B题"],
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_load_context_fails_without_problem_md(tmp_path: Path):
    problem_root = tmp_path / "competition" / "2025" / "B题"
    (problem_root / "附件").mkdir(parents=True)
    (problem_root / "paper" / "sections").mkdir(parents=True)
    (problem_root / "outputs").mkdir(parents=True)
    (problem_root / "paper" / "metadata.tex").write_text("", encoding="utf-8")
    (problem_root / "paper" / "main.tex").write_text("", encoding="utf-8")

    state = build_initial_state(problem_root)
    with pytest.raises(FileNotFoundError):
        load_context(state)


def test_runner_b_2025_generates_artifacts():
    result = run_runner()
    assert result.returncode == 0, result.stdout + result.stderr

    payload = json.loads(result.stdout)
    assert payload["run_status"] == "compiled"

    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    results_path = problem_root / "outputs" / "results.json"
    assert results_path.exists()
    assert (problem_root / "outputs" / "paper.pdf").exists()
    assert (problem_root / "paper" / "sections" / "results.tex").exists()
    figures = list((problem_root / "outputs" / "figures").glob("*.png"))
    assert len(figures) >= 2

    results_payload = json.loads(results_path.read_text(encoding="utf-8"))
    assert results_payload["summary"]["solver_strategy"] == "baseline_sic_joint_n_d_hybrid_period"
    assert results_payload["summary"]["estimated_thickness_um"] > 0
    assert results_payload["summary"]["estimated_refractive_index"] > 1
    assert results_payload["summary"]["official_method"] == "joint_hybrid_period"
    assert results_payload["summary"]["fallback_method"] == "fft_period_only"
    assert results_payload["summary"]["recommended_method"] in {
        "joint_hybrid_period",
        "fft_period_only",
    }
    assert "selection_reason" in results_payload["summary"]
    assert "joint_fit_rmse_cm_inv" in results_payload["summary"]
    assert "joint_fit_status" in results_payload["summary"]
    assert set(results_payload["reliability"]) == {
        "residuals",
        "sensitivity",
        "method_comparison",
        "failure_criteria",
    }
    assert len(results_payload["reliability"]["sensitivity"]["samples"]) == 25
    assert "prior_ablation" in results_payload["reliability"]["sensitivity"]
    assert "full_spectrum_by_attachment" in results_payload["reliability"]["residuals"]
    assert "full_spectrum_summary" in results_payload["reliability"]["residuals"]
    assert "proxy_oscillation_mean_rmse" in results_payload["reliability"]["residuals"]
    assert "proxy_oscillation_mean_normalized_rmse" in results_payload["reliability"]["residuals"]
    assert "mean_evaluated_normalized_rmse" in results_payload["reliability"]["residuals"]["full_spectrum_summary"]
    assert results_payload["reliability"]["method_comparison"]["summary"]["recommended_method"] in {
        "joint_hybrid_period",
        "fft_period_only",
    }
    assert results_payload["reliability"]["method_comparison"]["summary"]["official_method"] == "joint_hybrid_period"
    assert results_payload["reliability"]["method_comparison"]["summary"]["fallback_method"] == "fft_period_only"
    assert "selection_reason" in results_payload["reliability"]["method_comparison"]["summary"]
    assert results_payload["reliability"]["failure_criteria"]["overall_reliability_level"] in {
        "stable",
        "warning",
        "degraded",
    }
    assert "estimated_thickness_um_at_joint_n" in results_payload["spectra"]["附件1"]
    assert "estimated_thickness_um_at_joint_n" in results_payload["spectra"]["附件2"]
    assumptions_text = (problem_root / "paper" / "sections" / "assumptions.tex").read_text(encoding="utf-8")
    assert "固定碳化硅折射率假设" not in assumptions_text
    results_text = (problem_root / "paper" / "sections" / "results.tex").read_text(encoding="utf-8")
    assert "总体可靠性等级" in results_text
    assert "正式主方法" in results_text
    assert "最终采用的方法" in results_text
    assert "采用理由" in results_text
    assert "正式评价波段" in results_text
    assert "prior 敏感性" in results_text
    assert "全谱级残差代理" not in results_text


@pytest.mark.parametrize(
    ("stage_flags"),
    [
        {"SHUMO_ENABLE_QWEN_PROBLEM_PARSER": "1"},
        {
            "SHUMO_ENABLE_QWEN_PROBLEM_PARSER": "1",
            "SHUMO_ENABLE_QWEN_TASK_PLANNER": "1",
        },
        {
            "SHUMO_ENABLE_QWEN_PROBLEM_PARSER": "1",
            "SHUMO_ENABLE_QWEN_TASK_PLANNER": "1",
            "SHUMO_ENABLE_QWEN_SECTION_WRITER": "1",
        },
    ],
)
def test_runner_b_2025_qwen_staged_flags_keep_pipeline_alive(stage_flags):
    result = run_runner(
        {
            "SHUMO_LLM_PROVIDER": "qwen",
            "DASHSCOPE_API_KEY": "test-key",
            "SHUMO_DISABLE_REMOTE_LLM": "1",
            **stage_flags,
        }
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["run_status"] == "compiled"
