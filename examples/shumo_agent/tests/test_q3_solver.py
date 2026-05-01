from pathlib import Path

from shumo_agent.services.si_multi_beam_solver import (
    _analyze_fft_harmonics,
    _detect_multi_beam_interference,
    _fit_airy_model,
    _fit_baseline,
    _joint_fit_si_thickness,
    solve_b_q3,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_q3_solver_returns_expected_structure():
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    sic_data = {"spectra": {"附件1": {"angle_deg": 10.0, "fft_period_cm_inv": 69.2}}}
    result = solve_b_q3(problem_root, problem_root / "outputs", sic_results=sic_data)

    assert result["problem_id"] == "2025-B-Q3"
    assert result["status"] == "q3_completed"
    assert "si_results" in result
    assert "si_joint_fit" in result
    assert "multi_beam_detection_summary" in result
    assert "sic_multi_beam_assessment" in result


def test_q3_si_results_have_expected_keys():
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    result = solve_b_q3(problem_root, problem_root / "outputs")

    for key in ("附件3", "附件4"):
        data = result["si_results"].get(key)
        assert data is not None, f"Missing {key} in si_results"
        assert "multi_beam_detection" in data
        assert "harmonic_analysis" in data
        assert "airy_fit" in data
        assert "single_angle_thickness" in data

        det = data["multi_beam_detection"]
        assert "detection_verdict" in det
        assert "detection_score" in det
        assert det["detection_score"] >= 1

        airy = data["airy_fit"]
        assert "airy_fit_success" in airy


def test_q3_airy_fit_success_for_both_attachments():
    """After fixing the angle hardcode bug, both Si Airy fits should succeed."""
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    result = solve_b_q3(problem_root, problem_root / "outputs")

    for key in ("附件3", "附件4"):
        airy = result["si_results"][key]["airy_fit"]
        assert airy["airy_fit_success"], f"{key} Airy fit should succeed"
        assert airy["airy_fitted_thickness_um"] > 0
        assert 3.0 <= airy["airy_fitted_refractive_index"] <= 4.0
        assert 0.0 <= airy["airy_fitted_finesse_coefficient"] <= 5.0


def test_q3_sic_assessment_is_negligible():
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    result = solve_b_q3(problem_root, problem_root / "outputs")

    sic = result["sic_multi_beam_assessment"]
    assert sic["sic_multi_beam_assessment"] == "negligible"
    assert sic["correction_applied"] is False
    assert "无需修正" in sic["correction_note"]


def test_q3_harmonic_analysis_detects_harmonics():
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    from shumo_agent.services.si_multi_beam_solver import _read_xlsx_two_columns

    x, raw = _read_xlsx_two_columns(problem_root / "附件" / "附件3.xlsx")
    baseline = _fit_baseline(raw)
    oscillation = raw - baseline

    harmonic = _analyze_fft_harmonics(x, oscillation, fft_period=124.0)
    assert harmonic["second_harmonic_ratio"] > 0.01
    assert harmonic["thd_estimate"] > 0.5
    assert harmonic["spectrum_complexity"] >= 1


def test_q3_joint_fit_returns_bounded_results():
    pairs = [(10.0, 117.5), (15.0, 124.25)]
    result = _joint_fit_si_thickness(pairs)
    assert result["estimated_thickness_um"] > 0
    assert 3.0 <= result["estimated_refractive_index"] <= 4.0
    assert result["joint_fit_rmse_cm_inv"] >= 0


def test_q3_multi_beam_detection_verdicts():
    """附件3 should be strong_multi_beam, 附件4 should be at least possible."""
    problem_root = PROJECT_ROOT / "competition" / "2025" / "B题"
    result = solve_b_q3(problem_root, problem_root / "outputs")

    det_3 = result["multi_beam_detection_summary"]["附件3.xlsx"]
    det_4 = result["multi_beam_detection_summary"]["附件4.xlsx"]

    assert det_3["verdict"] in ("strong_multi_beam", "possible_multi_beam")
    assert det_4["verdict"] in ("possible_multi_beam", "strong_multi_beam")
    assert det_3["score"] >= det_4["score"]
