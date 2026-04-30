from pathlib import Path
import math

import numpy as np

from shumo_agent.services.b_problem_solver import (
    _build_exclusion_mask_from_residuals,
    _build_prior_ablation_summary,
    _build_synthetic_dual_angle_samples,
    _configure_matplotlib_fonts,
    _estimate_fft_period,
    _estimate_peak_period,
    _estimate_periods_for_signal,
    _fit_full_spectrum_pointwise_model,
    _fit_baseline,
    _predict_period_cm_inv,
    _read_xlsx_two_columns,
    _solve_joint_fit_from_signals,
    _solve_joint_thickness_and_refractive_index,
    solve_b_phase_one,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_read_xlsx_two_columns():
    x, y = _read_xlsx_two_columns(PROJECT_ROOT / "competition" / "2025" / "B题" / "附件" / "附件1.xlsx")
    assert len(x) == len(y)
    assert len(x) > 7000
    assert x[0] < x[-1]


def test_period_estimators_return_positive_values():
    x, y = _read_xlsx_two_columns(PROJECT_ROOT / "competition" / "2025" / "B题" / "附件" / "附件1.xlsx")
    baseline = _fit_baseline(y)
    oscillation = y - baseline
    fft_period, _, _ = _estimate_fft_period(x, oscillation)
    peak_period, peaks = _estimate_peak_period(x, oscillation, fft_period)
    assert fft_period > 0
    assert peak_period > 0
    assert len(peaks) > 1


def test_configure_matplotlib_fonts_prefers_installed_chinese_fonts():
    configured = _configure_matplotlib_fonts({"SimHei", "DejaVu Sans"})
    assert configured == ["SimHei"]


def test_b_solver_returns_positive_thickness_and_refractive_index():
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    payload = solve_b_phase_one(problem_root, problem_root / "outputs")
    assert payload["summary"]["solver_strategy"] == "baseline_sic_joint_n_d_hybrid_period"
    assert payload["summary"]["estimated_thickness_um"] > 0
    assert payload["summary"]["estimated_refractive_index"] > 1
    assert payload["summary"]["official_method"] == "joint_hybrid_period"
    assert payload["summary"]["fallback_method"] == "fft_period_only"
    assert payload["summary"]["recommended_method"] in {
        "joint_hybrid_period",
        "fft_period_only",
    }
    assert "selection_reason" in payload["summary"]
    assert "joint_fit_rmse_cm_inv" in payload["summary"]
    assert "joint_fit_status" in payload["summary"]
    assert "estimated_thickness_um_at_joint_n" in payload["spectra"]["附件1"]
    assert "estimated_thickness_um_at_joint_n" in payload["spectra"]["附件2"]
    assert set(payload["reliability"]) == {
        "residuals",
        "sensitivity",
        "method_comparison",
        "failure_criteria",
    }
    assert "period_residuals_cm_inv" in payload["reliability"]["residuals"]
    assert "period_residual_rmse_cm_inv" in payload["reliability"]["residuals"]
    assert "max_abs_period_residual_cm_inv" in payload["reliability"]["residuals"]
    assert "proxy_oscillation_rmse_by_attachment" in payload["reliability"]["residuals"]
    assert "proxy_oscillation_max_abs_residual_by_attachment" in payload["reliability"]["residuals"]
    assert "proxy_oscillation_normalized_rmse_by_attachment" in payload["reliability"]["residuals"]
    assert "proxy_oscillation_mean_rmse" in payload["reliability"]["residuals"]
    assert "proxy_oscillation_mean_normalized_rmse" in payload["reliability"]["residuals"]
    assert "full_spectrum_by_attachment" in payload["reliability"]["residuals"]
    assert "full_spectrum_summary" in payload["reliability"]["residuals"]
    assert "mean_evaluated_normalized_rmse" in payload["reliability"]["residuals"]["full_spectrum_summary"]
    assert len(payload["reliability"]["sensitivity"]["samples"]) == 25
    assert "sensitivity_note" in payload["reliability"]["sensitivity"]["summary"]
    assert "prior_ablation" in payload["reliability"]["sensitivity"]
    assert "prior_dependence_level" in payload["reliability"]["sensitivity"]["prior_ablation"]["summary"]
    assert set(payload["reliability"]["method_comparison"]).issuperset(
        {"fft_period_only", "peak_period_only", "joint_hybrid_period", "summary"}
    )
    assert payload["reliability"]["method_comparison"]["summary"]["official_method"] == "joint_hybrid_period"
    assert payload["reliability"]["method_comparison"]["summary"]["fallback_method"] == "fft_period_only"
    assert payload["reliability"]["method_comparison"]["summary"]["recommended_method"] in {
        "joint_hybrid_period",
        "fft_period_only",
    }
    assert "selection_reason" in payload["reliability"]["method_comparison"]["summary"]
    assert "ranking_by_selection_score" in payload["reliability"]["method_comparison"]["summary"]
    assert payload["reliability"]["method_comparison"]["joint_hybrid_period"]["selection_role"] == "official_method"
    assert payload["reliability"]["method_comparison"]["fft_period_only"]["selection_role"] == "fallback_method"
    assert payload["reliability"]["method_comparison"]["peak_period_only"]["selection_role"] == "supporting_comparator"
    assert "mean_proxy_oscillation_rmse" in payload["reliability"]["method_comparison"]["joint_hybrid_period"]
    assert "mean_proxy_oscillation_normalized_rmse" in payload["reliability"]["method_comparison"]["joint_hybrid_period"]
    assert "mean_proxy_oscillation_rmse" in payload["reliability"]["method_comparison"]["fft_period_only"]
    assert "mean_proxy_oscillation_normalized_rmse" in payload["reliability"]["method_comparison"]["fft_period_only"]
    assert "mean_full_spectrum_normalized_rmse" in payload["reliability"]["method_comparison"]["joint_hybrid_period"]
    assert "mean_evaluated_full_spectrum_normalized_rmse" in payload["reliability"]["method_comparison"]["joint_hybrid_period"]
    assert "excluded_fraction_mean" in payload["reliability"]["method_comparison"]["joint_hybrid_period"]
    assert payload["reliability"]["failure_criteria"]["overall_reliability_level"] in {
        "stable",
        "warning",
        "degraded",
    }
    assert "full_spectrum_gate_failed" in payload["reliability"]["failure_criteria"]
    assert "anomaly_screening_gate_failed" in payload["reliability"]["failure_criteria"]
    assert "prior_dependence_gate_failed" in payload["reliability"]["failure_criteria"]


def test_joint_solver_returns_bounded_positive_solution():
    solution = _solve_joint_thickness_and_refractive_index(
        [(10.0, 79.322998076921), (15.0, 76.98831029411551)]
    )
    assert solution["estimated_thickness_um"] > 0
    assert 2.0 <= solution["estimated_refractive_index"] <= 3.5
    assert solution["joint_fit_rmse_cm_inv"] >= 0


def test_joint_solver_marks_boundary_hits_for_conflicting_periods():
    solution = _solve_joint_thickness_and_refractive_index([(10.0, 30.0), (15.0, 100.0)])
    assert solution["joint_fit_status"] == "constrained_degenerate"
    assert solution["refractive_index_hit_boundary"] or solution["thickness_hit_boundary"]


def test_synthetic_period_estimators_match_known_period():
    thickness_um = 24.5
    refractive_index = 2.62
    samples = _build_synthetic_dual_angle_samples(thickness_um, refractive_index, difficulty="easy")
    x, y = samples["10deg"]
    estimation = _estimate_periods_for_signal(x, y)
    expected_period = 1.0 / (
        2.0 * (thickness_um / 1e4) * math.sqrt(refractive_index**2 - math.sin(math.radians(10.0)) ** 2)
    )
    assert abs(estimation["fft_period_cm_inv"] - expected_period) < 4.0
    assert abs(estimation["peak_period_cm_inv"] - expected_period) < 3.0


def test_full_spectrum_fit_prefers_true_parameters():
    d_true = 24.5
    n_true = 2.62
    x, y = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="easy")["10deg"]
    truth_fit = _fit_full_spectrum_pointwise_model(x, y, d_true, n_true, 10.0)
    perturbed_fit = _fit_full_spectrum_pointwise_model(x, y, d_true * 1.05, n_true * 0.97, 10.0)
    assert truth_fit["normalized_rmse"] < perturbed_fit["normalized_rmse"]


def test_anomaly_screening_marks_local_contamination():
    d_true = 24.5
    n_true = 2.62
    x, y = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="easy")["10deg"]
    y = y.copy()
    y[800:980] += 3.0
    fit = _fit_full_spectrum_pointwise_model(x, y, d_true, n_true, 10.0)
    screening = _build_exclusion_mask_from_residuals(x, fit["residuals"])
    assert screening["excluded_ranges_cm_inv"]
    assert screening["excluded_fraction"] > 0.0


def test_prior_ablation_exposes_prior_dependence_on_clean_synthetic_signal():
    d_true = 24.5
    n_true = 2.62
    samples = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="easy")
    signal_payload = {
        "10deg": {
            "x": samples["10deg"][0],
            "raw": samples["10deg"][1],
            "oscillation": samples["10deg"][1] - _fit_baseline(samples["10deg"][1]),
            "angle_deg": 10.0,
        },
        "15deg": {
            "x": samples["15deg"][0],
            "raw": samples["15deg"][1],
            "oscillation": samples["15deg"][1] - _fit_baseline(samples["15deg"][1]),
            "angle_deg": 15.0,
        },
    }
    angle_period_pairs = [
        (10.0, _predict_period_cm_inv(d_true, 10.0, n_true)),
        (15.0, _predict_period_cm_inv(d_true, 15.0, n_true)),
    ]
    exclusion_masks = {
        key: np.zeros(len(value["x"]), dtype=bool)
        for key, value in signal_payload.items()
    }
    prior_ablation = _build_prior_ablation_summary(signal_payload, angle_period_pairs, exclusion_masks)
    assert prior_ablation["summary"]["prior_dependence_level"] == "warning"
    assert prior_ablation["summary"]["max_evaluated_rmse_ratio"] < 1.02
    no_prior = next(item for item in prior_ablation["scenarios"] if item["label"] == "no_prior")
    assert abs(no_prior["estimated_thickness_um"] - d_true) < 1e-6
    assert abs(no_prior["estimated_refractive_index"] - n_true) < 1e-6


def test_synthetic_solver_recovers_truth_easy():
    d_true = 24.5
    n_true = 2.62
    samples = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="easy")
    result = _solve_joint_fit_from_signals(
        [
            (10.0, *samples["10deg"]),
            (15.0, *samples["15deg"]),
        ]
    )
    joint_fit = result["joint_fit"]
    assert joint_fit["joint_fit_status"] == "ok"
    assert not joint_fit["refractive_index_hit_boundary"]
    assert not joint_fit["thickness_hit_boundary"]
    assert abs(joint_fit["estimated_thickness_um"] - d_true) <= 0.8
    assert abs(joint_fit["estimated_refractive_index"] - n_true) <= 0.05


def test_synthetic_solver_recovers_truth_medium():
    d_true = 24.5
    n_true = 2.62
    samples = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="medium")
    result = _solve_joint_fit_from_signals(
        [
            (10.0, *samples["10deg"]),
            (15.0, *samples["15deg"]),
        ]
    )
    joint_fit = result["joint_fit"]
    assert joint_fit["joint_fit_status"] == "ok"
    assert not joint_fit["refractive_index_hit_boundary"]
    assert not joint_fit["thickness_hit_boundary"]
    assert abs(joint_fit["estimated_thickness_um"] - d_true) <= 1.3
    assert abs(joint_fit["estimated_refractive_index"] - n_true) <= 0.08


def test_synthetic_solver_hard_case_stays_non_degenerate():
    d_true = 24.5
    n_true = 2.62
    samples = _build_synthetic_dual_angle_samples(d_true, n_true, difficulty="hard")
    result = _solve_joint_fit_from_signals(
        [
            (10.0, *samples["10deg"]),
            (15.0, *samples["15deg"]),
        ]
    )
    joint_fit = result["joint_fit"]
    assert joint_fit["joint_fit_status"] == "ok"
    assert not joint_fit["refractive_index_hit_boundary"]
    assert not joint_fit["thickness_hit_boundary"]
    assert abs(joint_fit["estimated_thickness_um"] - d_true) <= 2.0
