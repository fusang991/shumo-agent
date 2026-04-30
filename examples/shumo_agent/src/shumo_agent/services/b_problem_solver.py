from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import matplotlib
import numpy as np
from scipy.optimize import least_squares
from scipy.signal import find_peaks, savgol_filter

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from shumo_agent.models import DEFAULT_SOLVER_STRATEGY


NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}

REFRACTIVE_INDEX_PRIOR_CENTER = 2.6
REFRACTIVE_INDEX_PRIOR_STD = 0.35
JOINT_FIT_INITIAL_THICKNESS_UM = 24.7
JOINT_FIT_N_BOUNDS = (2.0, 3.5)
JOINT_FIT_THICKNESS_BOUNDS_UM = (1.0, 200.0)
JOINT_FIT_BOUNDARY_TOL = 1e-3
RELIABILITY_RMSE_THRESHOLD = 2.0
RELIABILITY_THICKNESS_STD_THRESHOLD_UM = 0.8
FULL_SPECTRUM_GATE_TOLERANCE_RATIO = 1.10
PROXY_RMSE_TOLERANCE_RATIO = 1.15
ANOMALY_ROBUST_Z_THRESHOLD = 3.0
ANOMALY_DILATION_POINTS = 20
ANOMALY_MIN_RUN_POINTS = 80
ANOMALY_MIN_SPAN_CM_INV = 10.0
ANOMALY_EXCLUDED_FRACTION_THRESHOLD = 0.15
PRIOR_DELTA_N_WARNING_THRESHOLD = 0.08
PRIOR_DELTA_D_UM_WARNING_THRESHOLD = 1.0
PRIOR_RMSE_RATIO_WARNING_THRESHOLD = 1.05
SENSITIVITY_RELATIVE_OFFSETS = (-0.03, -0.01, 0.0, 0.01, 0.03)
SYNTHETIC_WAVENUMBER_START = 950.0
SYNTHETIC_WAVENUMBER_STOP = 1850.0
SYNTHETIC_NUM_POINTS = 2400
OFFICIAL_METHOD_NAME = "joint_hybrid_period"
FALLBACK_METHOD_NAME = "fft_period_only"
SUPPORTING_COMPARATOR_NAME = "peak_period_only"
ANGLE_BY_FILE = {
    "附件1.xlsx": 10.0,
    "附件2.xlsx": 15.0,
}
CHINESE_FONT_CANDIDATES = (
    "Microsoft YaHei",
    "SimHei",
    "SimSun",
    "KaiTi",
    "FangSong",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "WenQuanYi Zen Hei",
    "Arial Unicode MS",
)
PRIOR_ABLATION_SCENARIOS = (
    {
        "label": "baseline_prior",
        "use_prior": True,
        "prior_center": REFRACTIVE_INDEX_PRIOR_CENTER,
        "prior_std": REFRACTIVE_INDEX_PRIOR_STD,
    },
    {
        "label": "weak_prior",
        "use_prior": True,
        "prior_center": REFRACTIVE_INDEX_PRIOR_CENTER,
        "prior_std": 1.0,
    },
    {
        "label": "no_prior",
        "use_prior": False,
        "prior_center": None,
        "prior_std": None,
    },
    {
        "label": "low_center_prior",
        "use_prior": True,
        "prior_center": 2.3,
        "prior_std": REFRACTIVE_INDEX_PRIOR_STD,
    },
    {
        "label": "high_center_prior",
        "use_prior": True,
        "prior_center": 2.9,
        "prior_std": REFRACTIVE_INDEX_PRIOR_STD,
    },
)


def _configure_matplotlib_fonts(installed_font_names: set[str] | None = None) -> list[str]:
    if installed_font_names is None:
        installed_font_names = {font.name for font in font_manager.fontManager.ttflist}

    available_fonts = [name for name in CHINESE_FONT_CANDIDATES if name in installed_font_names]
    configured_fonts = available_fonts or ["DejaVu Sans"]
    plt.rcParams["font.family"] = ["sans-serif"]
    plt.rcParams["font.sans-serif"] = [*configured_fonts, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return configured_fonts


_configure_matplotlib_fonts()


def _read_xlsx_two_columns(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rel_map = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
        sheet = workbook.find("m:sheets", NS)[0]
        rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        sheet_path = "xl/" + rel_map[rid]
        root = ET.fromstring(archive.read(sheet_path))
        rows = root.find("m:sheetData", NS)

        data: list[tuple[float, float]] = []
        for row in rows[1:]:
            values: list[str] = []
            for cell in row:
                raw = cell.find("m:v", NS)
                values.append(raw.text if raw is not None else "")
            if len(values) < 2 or not values[0] or not values[1]:
                continue
            data.append((float(values[0]), float(values[1])))

    array = np.asarray(data, dtype=float)
    array = array[np.argsort(array[:, 0])]
    trimmed = array[1:-1]
    return trimmed[:, 0], trimmed[:, 1]


def _fit_baseline(y: np.ndarray) -> np.ndarray:
    window = min(max(101, len(y) // 15 * 2 + 1), 301)
    if len(y) < 7:
        return np.full_like(y, float(np.mean(y)))
    if window >= len(y):
        window = len(y) - 1 if len(y) % 2 == 0 else len(y)
    if window < 5:
        window = 5 if len(y) >= 5 else len(y)
    if window % 2 == 0:
        window += 1
    if window > len(y):
        window = len(y) - 1 if len(y) % 2 == 0 else len(y)
    return savgol_filter(y, window_length=window, polyorder=3)


def _estimate_fft_period(x: np.ndarray, oscillation: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    dx = float(np.median(np.diff(x)))
    spectrum = np.abs(np.fft.rfft(oscillation - np.mean(oscillation)))
    freqs = np.fft.rfftfreq(len(oscillation), d=dx)
    valid = freqs > 0
    freqs = freqs[valid]
    spectrum = spectrum[valid]
    dominant_period = 1.0 / float(freqs[np.argmax(spectrum)])
    return dominant_period, freqs, spectrum


def _estimate_peak_period(
    x: np.ndarray,
    oscillation: np.ndarray,
    fft_period: float,
) -> tuple[float, np.ndarray]:
    dx = float(np.median(np.diff(x)))
    distance = max(int(0.6 * fft_period / dx), 5)
    prominence = max(np.std(oscillation) * 0.2, 0.05)
    peaks, _ = find_peaks(oscillation, distance=distance, prominence=prominence)
    if len(peaks) < 2:
        return fft_period, peaks
    peak_period = float(np.median(np.diff(x[peaks])))
    return peak_period, peaks


def _period_to_thickness_um(period_cm_inv: float, angle_deg: float, refractive_index: float) -> float:
    angle_rad = math.radians(angle_deg)
    denominator = 2.0 * period_cm_inv * math.sqrt(refractive_index**2 - math.sin(angle_rad) ** 2)
    thickness_cm = 1.0 / denominator
    return thickness_cm * 1e4


def _predict_period_cm_inv(thickness_um: float, angle_deg: float, refractive_index: float) -> float:
    angle_rad = math.radians(angle_deg)
    thickness_cm = thickness_um / 1e4
    denominator = 2.0 * thickness_cm * math.sqrt(refractive_index**2 - math.sin(angle_rad) ** 2)
    return 1.0 / denominator


def _is_close_to_boundary(value: float, bounds: tuple[float, float], tolerance: float = JOINT_FIT_BOUNDARY_TOL) -> bool:
    lower, upper = bounds
    return abs(value - lower) <= tolerance or abs(value - upper) <= tolerance


def _joint_fit_residuals(
    params: np.ndarray,
    angle_period_pairs: list[tuple[float, float]],
    prior_center: float | None,
    prior_std: float | None,
    use_prior: bool,
) -> np.ndarray:
    thickness_um, refractive_index = params
    residuals = [
        _predict_period_cm_inv(thickness_um, angle_deg, refractive_index) - period_cm_inv
        for angle_deg, period_cm_inv in angle_period_pairs
    ]
    if use_prior and prior_center is not None and prior_std is not None:
        residuals.append((refractive_index - prior_center) / prior_std)
    return np.asarray(residuals, dtype=float)


def _solve_joint_thickness_and_refractive_index(
    angle_period_pairs: list[tuple[float, float]],
    *,
    prior_center: float | None = REFRACTIVE_INDEX_PRIOR_CENTER,
    prior_std: float | None = REFRACTIVE_INDEX_PRIOR_STD,
    use_prior: bool = True,
) -> dict:
    initial_guess = np.asarray(
        [JOINT_FIT_INITIAL_THICKNESS_UM, REFRACTIVE_INDEX_PRIOR_CENTER],
        dtype=float,
    )
    bounds = (
        np.asarray([JOINT_FIT_THICKNESS_BOUNDS_UM[0], JOINT_FIT_N_BOUNDS[0]], dtype=float),
        np.asarray([JOINT_FIT_THICKNESS_BOUNDS_UM[1], JOINT_FIT_N_BOUNDS[1]], dtype=float),
    )
    try:
        result = least_squares(
            _joint_fit_residuals,
            x0=initial_guess,
            bounds=bounds,
            args=(angle_period_pairs, prior_center, prior_std, use_prior),
        )
        thickness_um = float(result.x[0])
        refractive_index = float(result.x[1])
        optimization_success = bool(result.success)
        optimization_message = str(result.message)
    except Exception as exc:
        thickness_um = float(initial_guess[0])
        refractive_index = float(initial_guess[1])
        optimization_success = False
        optimization_message = f"joint least squares failed: {exc}"

    predicted_periods = [
        _predict_period_cm_inv(thickness_um, angle_deg, refractive_index)
        for angle_deg, _ in angle_period_pairs
    ]
    period_residuals = [
        predicted - observed
        for predicted, (_, observed) in zip(predicted_periods, angle_period_pairs)
    ]
    joint_fit_rmse_cm_inv = float(np.sqrt(np.mean(np.square(period_residuals))))
    thickness_hit_boundary = _is_close_to_boundary(thickness_um, JOINT_FIT_THICKNESS_BOUNDS_UM)
    refractive_index_hit_boundary = _is_close_to_boundary(refractive_index, JOINT_FIT_N_BOUNDS)
    joint_fit_status = (
        "ok"
        if optimization_success and not thickness_hit_boundary and not refractive_index_hit_boundary
        else "constrained_degenerate"
    )

    return {
        "estimated_thickness_um": thickness_um,
        "estimated_refractive_index": refractive_index,
        "joint_fit_rmse_cm_inv": joint_fit_rmse_cm_inv,
        "refractive_index_prior_center": prior_center if use_prior else None,
        "refractive_index_hit_boundary": refractive_index_hit_boundary,
        "thickness_hit_boundary": thickness_hit_boundary,
        "joint_fit_status": joint_fit_status,
        "optimization_success": optimization_success,
        "optimization_message": optimization_message,
        "predicted_periods_cm_inv": predicted_periods,
        "period_residuals_cm_inv": period_residuals,
        "use_prior": use_prior,
        "prior_std": prior_std if use_prior else None,
    }


def _build_residual_summary(
    observed_periods_cm_inv: list[float],
    predicted_periods_cm_inv: list[float],
    period_residuals_cm_inv: list[float],
) -> dict:
    residual_rmse = float(np.sqrt(np.mean(np.square(period_residuals_cm_inv))))
    max_abs_residual = float(np.max(np.abs(period_residuals_cm_inv)))
    return {
        "observed_periods_cm_inv": [round(value, 6) for value in observed_periods_cm_inv],
        "predicted_periods_cm_inv": [round(value, 6) for value in predicted_periods_cm_inv],
        "period_residuals_cm_inv": [round(value, 6) for value in period_residuals_cm_inv],
        "period_residual_rmse_cm_inv": round(residual_rmse, 6),
        "max_abs_period_residual_cm_inv": round(max_abs_residual, 6),
    }


def _evaluate_period_residuals(
    angle_period_pairs: list[tuple[float, float]],
    thickness_um: float,
    refractive_index: float,
) -> tuple[list[float], list[float], float, float]:
    predicted_periods = [
        _predict_period_cm_inv(thickness_um, angle_deg, refractive_index)
        for angle_deg, _ in angle_period_pairs
    ]
    residuals = [
        predicted - observed
        for predicted, (_, observed) in zip(predicted_periods, angle_period_pairs)
    ]
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    max_abs_residual = float(np.max(np.abs(residuals)))
    return predicted_periods, residuals, rmse, max_abs_residual


def _fit_proxy_oscillation_model(
    x: np.ndarray,
    oscillation: np.ndarray,
    period_cm_inv: float,
) -> dict[str, float]:
    omega = 2.0 * math.pi / period_cm_inv
    design = np.column_stack([np.sin(omega * x), np.cos(omega * x)])
    coeffs, *_ = np.linalg.lstsq(design, oscillation, rcond=None)
    fitted = design @ coeffs
    residuals = oscillation - fitted
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    max_abs_residual = float(np.max(np.abs(residuals)))
    oscillation_std = float(np.std(oscillation))
    normalized_rmse = 0.0 if oscillation_std <= 1e-12 else rmse / oscillation_std
    return {
        "rmse": rmse,
        "max_abs_residual": max_abs_residual,
        "normalized_rmse": normalized_rmse,
    }


def _build_proxy_oscillation_residual_summary(
    signal_payload: dict[str, dict[str, np.ndarray]],
    spectra_payload: dict[str, dict],
    period_source: str,
) -> dict:
    rmse_by_attachment: dict[str, float] = {}
    max_abs_by_attachment: dict[str, float] = {}
    normalized_rmse_by_attachment: dict[str, float] = {}

    for attachment_key, signal in signal_payload.items():
        metrics = _fit_proxy_oscillation_model(
            signal["x"],
            signal["oscillation"],
            spectra_payload[attachment_key][period_source],
        )
        rmse_by_attachment[attachment_key] = round(metrics["rmse"], 6)
        max_abs_by_attachment[attachment_key] = round(metrics["max_abs_residual"], 6)
        normalized_rmse_by_attachment[attachment_key] = round(metrics["normalized_rmse"], 6)

    return {
        "proxy_oscillation_rmse_by_attachment": rmse_by_attachment,
        "proxy_oscillation_max_abs_residual_by_attachment": max_abs_by_attachment,
        "proxy_oscillation_normalized_rmse_by_attachment": normalized_rmse_by_attachment,
        "proxy_oscillation_mean_rmse": round(float(np.mean(list(rmse_by_attachment.values()))), 6),
        "proxy_oscillation_mean_normalized_rmse": round(float(np.mean(list(normalized_rmse_by_attachment.values()))), 6),
    }


def _build_sensitivity_summary(
    angle_period_pairs: list[tuple[float, float]],
    thickness_um: float,
    refractive_index: float,
) -> dict:
    samples: list[dict] = []
    for delta_n_ratio in SENSITIVITY_RELATIVE_OFFSETS:
        for delta_d_ratio in SENSITIVITY_RELATIVE_OFFSETS:
            perturbed_n = refractive_index * (1.0 + delta_n_ratio)
            perturbed_d = thickness_um * (1.0 + delta_d_ratio)
            _, _, rmse, max_abs_residual = _evaluate_period_residuals(
                angle_period_pairs,
                thickness_um=perturbed_d,
                refractive_index=perturbed_n,
            )
            samples.append(
                {
                    "label": f"n{delta_n_ratio:+.0%}_d{delta_d_ratio:+.0%}",
                    "delta_n_ratio": delta_n_ratio,
                    "delta_d_ratio": delta_d_ratio,
                    "rmse_cm_inv": round(rmse, 6),
                    "max_abs_period_residual_cm_inv": round(max_abs_residual, 6),
                }
            )

    best_sample = min(samples, key=lambda item: item["rmse_cm_inv"])
    worst_sample = max(samples, key=lambda item: item["rmse_cm_inv"])
    center_sample = next(item for item in samples if item["delta_n_ratio"] == 0.0 and item["delta_d_ratio"] == 0.0)
    small_perturbation_samples = [
        item
        for item in samples
        if max(abs(item["delta_n_ratio"]), abs(item["delta_d_ratio"])) <= 0.01 and item["label"] != center_sample["label"]
    ]
    small_perturbation_rmse_ceiling = max(
        (item["rmse_cm_inv"] for item in small_perturbation_samples),
        default=center_sample["rmse_cm_inv"],
    )
    sensitivity_note = (
        "局部稳定：在 ±1% 参数扰动范围内，残差变化较小。"
        if small_perturbation_rmse_ceiling <= center_sample["rmse_cm_inv"] + 0.3
        else "对参数偏移敏感：小幅参数扰动会明显放大残差。"
    )
    return {
        "grid_definition": {
            "refractive_index_relative_offsets": list(SENSITIVITY_RELATIVE_OFFSETS),
            "thickness_relative_offsets": list(SENSITIVITY_RELATIVE_OFFSETS),
        },
        "samples": samples,
        "summary": {
            "best_sample_label": best_sample["label"],
            "worst_sample_label": worst_sample["label"],
            "rmse_range_cm_inv": [
                round(min(item["rmse_cm_inv"] for item in samples), 6),
                round(max(item["rmse_cm_inv"] for item in samples), 6),
            ],
            "max_abs_period_residual_range_cm_inv": [
                round(min(item["max_abs_period_residual_cm_inv"] for item in samples), 6),
                round(max(item["max_abs_period_residual_cm_inv"] for item in samples), 6),
            ],
            "sensitivity_note": sensitivity_note,
        },
    }


def _build_full_spectrum_design(x: np.ndarray, period_cm_inv: float) -> np.ndarray:
    centered_x = x - float(np.mean(x))
    omega = 2.0 * math.pi / period_cm_inv
    return np.column_stack(
        [
            np.ones_like(x),
            centered_x,
            np.sin(omega * x),
            np.cos(omega * x),
        ]
    )


def _fit_full_spectrum_pointwise_model(
    x: np.ndarray,
    raw: np.ndarray,
    thickness_um: float,
    refractive_index: float,
    angle_deg: float,
    *,
    fit_mask: np.ndarray | None = None,
) -> dict:
    period_cm_inv = _predict_period_cm_inv(thickness_um, angle_deg, refractive_index)
    design = _build_full_spectrum_design(x, period_cm_inv)
    if fit_mask is None:
        fit_mask = np.ones(len(x), dtype=bool)
    fit_mask = np.asarray(fit_mask, dtype=bool)
    if int(np.count_nonzero(fit_mask)) < design.shape[1]:
        fit_mask = np.ones(len(x), dtype=bool)

    coeffs, *_ = np.linalg.lstsq(design[fit_mask], raw[fit_mask], rcond=None)
    fitted = design @ coeffs
    residuals = raw - fitted
    raw_std = float(np.std(raw))
    fit_residuals = residuals[fit_mask]
    rmse = float(np.sqrt(np.mean(np.square(fit_residuals))))
    normalized_rmse = 0.0 if raw_std <= 1e-12 else rmse / raw_std
    return {
        "period_cm_inv": period_cm_inv,
        "coefficients": coeffs,
        "fitted": fitted,
        "residuals": residuals,
        "rmse": rmse,
        "normalized_rmse": normalized_rmse,
    }


def _mask_to_ranges_cm_inv(x: np.ndarray, mask: np.ndarray) -> list[list[float]]:
    mask = np.asarray(mask, dtype=bool)
    if not np.any(mask):
        return []
    ranges: list[list[float]] = []
    start_index: int | None = None
    for index, is_on in enumerate(mask):
        if is_on and start_index is None:
            start_index = index
        if start_index is not None and (index == len(mask) - 1 or not mask[index + 1]):
            end_index = index
            ranges.append([round(float(x[start_index]), 6), round(float(x[end_index]), 6)])
            start_index = None
    return ranges


def _format_ranges_for_note(ranges: list[list[float]]) -> str:
    if not ranges:
        return "无"
    return "、".join(f"[{start:.3f}, {end:.3f}]" for start, end in ranges)


def _build_exclusion_mask_from_residuals(x: np.ndarray, residuals: np.ndarray) -> dict:
    median_residual = float(np.median(residuals))
    mad = float(np.median(np.abs(residuals - median_residual)))
    robust_sigma = max(1.4826 * mad, 1e-8)
    candidate_mask = np.abs(residuals) / robust_sigma > ANOMALY_ROBUST_Z_THRESHOLD

    if np.any(candidate_mask):
        kernel = np.ones(2 * ANOMALY_DILATION_POINTS + 1, dtype=int)
        dilated_mask = np.convolve(candidate_mask.astype(int), kernel, mode="same") > 0
    else:
        dilated_mask = np.zeros_like(candidate_mask, dtype=bool)

    retained_mask = np.zeros_like(dilated_mask, dtype=bool)
    start_index: int | None = None
    for index, is_on in enumerate(dilated_mask):
        if is_on and start_index is None:
            start_index = index
        if start_index is not None and (index == len(dilated_mask) - 1 or not dilated_mask[index + 1]):
            end_index = index
            span_cm_inv = float(x[end_index] - x[start_index])
            if (end_index - start_index + 1) >= ANOMALY_MIN_RUN_POINTS or span_cm_inv >= ANOMALY_MIN_SPAN_CM_INV:
                retained_mask[start_index : end_index + 1] = True
            start_index = None

    included_mask = ~retained_mask
    return {
        "excluded_mask": retained_mask,
        "included_mask": included_mask,
        "excluded_ranges_cm_inv": _mask_to_ranges_cm_inv(x, retained_mask),
        "included_ranges_cm_inv": _mask_to_ranges_cm_inv(x, included_mask),
        "excluded_fraction": float(np.mean(retained_mask)),
        "robust_sigma": robust_sigma,
    }


def _build_screening_note(full_spectrum_by_attachment: dict[str, dict]) -> str:
    fragments = []
    for attachment_key, payload in full_spectrum_by_attachment.items():
        included = _format_ranges_for_note(payload["included_ranges_cm_inv"])
        excluded = _format_ranges_for_note(payload["excluded_ranges_cm_inv"])
        fragments.append(
            f"{attachment_key} 正式评价波段为 {included}；剔除低可信波段 {excluded}；"
            f"剔除比例 {payload['excluded_fraction']:.3f}"
        )
    return " ".join(fragments)


def _evaluate_full_spectrum_payload(
    signal_payload: dict[str, dict[str, np.ndarray]],
    thickness_um: float,
    refractive_index: float,
    *,
    exclusion_masks: dict[str, np.ndarray] | None = None,
) -> dict:
    full_spectrum_by_attachment: dict[str, dict] = {}
    diagnostics: dict[str, dict] = {}

    for attachment_key, signal in signal_payload.items():
        x = signal["x"]
        raw = signal["raw"]
        angle_deg = signal["angle_deg"]
        all_point_fit = _fit_full_spectrum_pointwise_model(
            x,
            raw,
            thickness_um=thickness_um,
            refractive_index=refractive_index,
            angle_deg=angle_deg,
        )
        excluded_mask = (
            np.asarray(exclusion_masks[attachment_key], dtype=bool)
            if exclusion_masks is not None and attachment_key in exclusion_masks
            else np.zeros(len(x), dtype=bool)
        )
        included_mask = ~excluded_mask
        evaluated_fit = _fit_full_spectrum_pointwise_model(
            x,
            raw,
            thickness_um=thickness_um,
            refractive_index=refractive_index,
            angle_deg=angle_deg,
            fit_mask=included_mask,
        )
        full_spectrum_by_attachment[attachment_key] = {
            "all_point_rmse": round(all_point_fit["rmse"], 6),
            "all_point_normalized_rmse": round(all_point_fit["normalized_rmse"], 6),
            "evaluated_rmse": round(evaluated_fit["rmse"], 6),
            "evaluated_normalized_rmse": round(evaluated_fit["normalized_rmse"], 6),
            "excluded_fraction": round(float(np.mean(excluded_mask)), 6),
            "included_ranges_cm_inv": _mask_to_ranges_cm_inv(x, included_mask),
            "excluded_ranges_cm_inv": _mask_to_ranges_cm_inv(x, excluded_mask),
        }
        diagnostics[attachment_key] = {
            "all_point_residuals": all_point_fit["residuals"],
            "evaluated_residuals": evaluated_fit["residuals"],
            "excluded_mask": excluded_mask,
            "included_mask": included_mask,
            "period_cm_inv": evaluated_fit["period_cm_inv"],
        }

    worst_attachment = max(
        full_spectrum_by_attachment.items(),
        key=lambda item: item[1]["evaluated_normalized_rmse"],
    )[0]
    summary = {
        "mean_all_point_normalized_rmse": round(
            float(np.mean([item["all_point_normalized_rmse"] for item in full_spectrum_by_attachment.values()])),
            6,
        ),
        "mean_evaluated_normalized_rmse": round(
            float(np.mean([item["evaluated_normalized_rmse"] for item in full_spectrum_by_attachment.values()])),
            6,
        ),
        "screening_note": _build_screening_note(full_spectrum_by_attachment),
        "worst_attachment": worst_attachment,
    }
    return {
        "full_spectrum_by_attachment": full_spectrum_by_attachment,
        "full_spectrum_summary": summary,
        "diagnostics": diagnostics,
    }


def _build_uniform_screening_masks_from_official(
    signal_payload: dict[str, dict[str, np.ndarray]],
    official_full_spectrum: dict,
) -> dict:
    exclusion_masks: dict[str, np.ndarray] = {}
    full_spectrum_by_attachment: dict[str, dict] = {}
    for attachment_key, signal in signal_payload.items():
        screening = _build_exclusion_mask_from_residuals(
            signal["x"],
            official_full_spectrum["diagnostics"][attachment_key]["all_point_residuals"],
        )
        exclusion_masks[attachment_key] = screening["excluded_mask"]
        full_spectrum_by_attachment[attachment_key] = {
            "all_point_rmse": round(
                official_full_spectrum["full_spectrum_by_attachment"][attachment_key]["all_point_rmse"],
                6,
            ),
            "all_point_normalized_rmse": round(
                official_full_spectrum["full_spectrum_by_attachment"][attachment_key]["all_point_normalized_rmse"],
                6,
            ),
            "evaluated_rmse": round(
                official_full_spectrum["full_spectrum_by_attachment"][attachment_key]["all_point_rmse"],
                6,
            ),
            "evaluated_normalized_rmse": round(
                official_full_spectrum["full_spectrum_by_attachment"][attachment_key]["all_point_normalized_rmse"],
                6,
            ),
            "excluded_fraction": round(screening["excluded_fraction"], 6),
            "included_ranges_cm_inv": screening["included_ranges_cm_inv"],
            "excluded_ranges_cm_inv": screening["excluded_ranges_cm_inv"],
        }
    return {
        "exclusion_masks": exclusion_masks,
        "full_spectrum_by_attachment": full_spectrum_by_attachment,
        "screening_note": _build_screening_note(full_spectrum_by_attachment),
    }


def _build_method_evaluation(
    method_name: str,
    method_config: dict,
    spectra_payload: dict[str, dict],
    signal_payload: dict[str, dict[str, np.ndarray]],
    *,
    exclusion_masks: dict[str, np.ndarray] | None = None,
) -> dict:
    angle_period_pairs = [
        (spectrum["angle_deg"], spectrum[method_config["period_source"]])
        for spectrum in spectra_payload.values()
    ]
    joint_fit = _solve_joint_thickness_and_refractive_index(angle_period_pairs)
    period_residual_summary = _build_residual_summary(
        observed_periods_cm_inv=[period for _, period in angle_period_pairs],
        predicted_periods_cm_inv=joint_fit["predicted_periods_cm_inv"],
        period_residuals_cm_inv=joint_fit["period_residuals_cm_inv"],
    )
    thicknesses = [
        _period_to_thickness_um(
            spectrum[method_config["period_source"]],
            angle_deg=spectrum["angle_deg"],
            refractive_index=joint_fit["estimated_refractive_index"],
        )
        for spectrum in spectra_payload.values()
    ]
    full_spectrum = _evaluate_full_spectrum_payload(
        signal_payload,
        thickness_um=joint_fit["estimated_thickness_um"],
        refractive_index=joint_fit["estimated_refractive_index"],
        exclusion_masks=exclusion_masks,
    )
    proxy_summary = _build_proxy_oscillation_residual_summary(
        signal_payload=signal_payload,
        spectra_payload=spectra_payload,
        period_source=method_config["period_source"],
    )
    excluded_fraction_mean = float(
        np.mean(
            [
                item["excluded_fraction"]
                for item in full_spectrum["full_spectrum_by_attachment"].values()
            ]
        )
    )
    cross_angle_std = float(np.std(thicknesses))
    status = (
        "stable"
        if (
            joint_fit["joint_fit_status"] == "ok"
            and not joint_fit["refractive_index_hit_boundary"]
            and not joint_fit["thickness_hit_boundary"]
            and cross_angle_std <= RELIABILITY_THICKNESS_STD_THRESHOLD_UM
        )
        else "warning"
    )
    return {
        "method_name": method_name,
        "selection_role": method_config["selection_role"],
        "period_source": method_config["period_source"],
        "comparison_note": method_config["comparison_note"],
        "joint_fit": joint_fit,
        "thicknesses": thicknesses,
        "estimated_thickness_um": float(np.mean(thicknesses)),
        "cross_angle_thickness_std_um": cross_angle_std,
        "period_residual_summary": period_residual_summary,
        "full_spectrum": full_spectrum,
        "proxy_summary": proxy_summary,
        "comparison_entry": {
            "period_source": method_config["period_source"],
            "estimated_thickness_um": round(float(np.mean(thicknesses)), 6),
            "estimated_refractive_index": round(joint_fit["estimated_refractive_index"], 6),
            "cross_angle_thickness_std_um": round(cross_angle_std, 6),
            "status": status,
            "comparison_note": method_config["comparison_note"],
            "mean_proxy_oscillation_rmse": proxy_summary["proxy_oscillation_mean_rmse"],
            "mean_proxy_oscillation_normalized_rmse": proxy_summary["proxy_oscillation_mean_normalized_rmse"],
            "mean_full_spectrum_normalized_rmse": full_spectrum["full_spectrum_summary"]["mean_all_point_normalized_rmse"],
            "mean_evaluated_full_spectrum_normalized_rmse": full_spectrum["full_spectrum_summary"]["mean_evaluated_normalized_rmse"],
            "excluded_fraction_mean": round(excluded_fraction_mean, 6),
            "selection_role": method_config["selection_role"],
        },
    }


def _build_prior_ablation_summary(
    signal_payload: dict[str, dict[str, np.ndarray]],
    angle_period_pairs: list[tuple[float, float]],
    exclusion_masks: dict[str, np.ndarray],
) -> dict:
    scenarios: list[dict] = []
    baseline_scenario: dict | None = None
    for scenario in PRIOR_ABLATION_SCENARIOS:
        joint_fit = _solve_joint_thickness_and_refractive_index(
            angle_period_pairs,
            prior_center=scenario["prior_center"],
            prior_std=scenario["prior_std"],
            use_prior=scenario["use_prior"],
        )
        full_spectrum = _evaluate_full_spectrum_payload(
            signal_payload,
            thickness_um=joint_fit["estimated_thickness_um"],
            refractive_index=joint_fit["estimated_refractive_index"],
            exclusion_masks=exclusion_masks,
        )
        scenario_payload = {
            "label": scenario["label"],
            "use_prior": scenario["use_prior"],
            "prior_center": scenario["prior_center"],
            "prior_std": scenario["prior_std"],
            "estimated_thickness_um": round(joint_fit["estimated_thickness_um"], 6),
            "estimated_refractive_index": round(joint_fit["estimated_refractive_index"], 6),
            "joint_fit_status": joint_fit["joint_fit_status"],
            "refractive_index_hit_boundary": joint_fit["refractive_index_hit_boundary"],
            "thickness_hit_boundary": joint_fit["thickness_hit_boundary"],
            "evaluated_normalized_rmse": full_spectrum["full_spectrum_summary"]["mean_evaluated_normalized_rmse"],
            "optimization_message": joint_fit["optimization_message"],
        }
        scenarios.append(scenario_payload)
        if scenario["label"] == "baseline_prior":
            baseline_scenario = scenario_payload

    assert baseline_scenario is not None
    baseline_rmse = max(float(baseline_scenario["evaluated_normalized_rmse"]), 1e-8)
    max_delta_n = max(
        abs(float(item["estimated_refractive_index"]) - float(baseline_scenario["estimated_refractive_index"]))
        for item in scenarios
    )
    max_delta_d_um = max(
        abs(float(item["estimated_thickness_um"]) - float(baseline_scenario["estimated_thickness_um"]))
        for item in scenarios
    )
    max_evaluated_rmse_ratio = max(float(item["evaluated_normalized_rmse"]) / baseline_rmse for item in scenarios)
    no_prior = next(item for item in scenarios if item["label"] == "no_prior")
    prior_dependence_level = "stable"
    if (
        no_prior["joint_fit_status"] != "ok"
        or no_prior["refractive_index_hit_boundary"]
        or no_prior["thickness_hit_boundary"]
        or max_delta_n > PRIOR_DELTA_N_WARNING_THRESHOLD
        or max_delta_d_um > PRIOR_DELTA_D_UM_WARNING_THRESHOLD
        or max_evaluated_rmse_ratio > PRIOR_RMSE_RATIO_WARNING_THRESHOLD
    ):
        prior_dependence_level = "warning"

    if prior_dependence_level == "stable":
        prior_sensitivity_note = (
            "n 在无 prior、弱 prior 和偏移 prior 场景下保持稳定，当前 n 的结论可视为并非被 prior 硬拉出来。"
        )
    else:
        prior_sensitivity_note = (
            "n 在无 prior、弱 prior 或偏移 prior 场景下存在明显漂移，当前 n 的结论仍不能认为完全摆脱了 prior 的牵引。"
        )

    return {
        "scenarios": scenarios,
        "summary": {
            "baseline_scenario": baseline_scenario["label"],
            "max_delta_n": round(max_delta_n, 6),
            "max_delta_d_um": round(max_delta_d_um, 6),
            "max_evaluated_rmse_ratio": round(max_evaluated_rmse_ratio, 6),
            "prior_dependence_level": prior_dependence_level,
            "prior_sensitivity_note": prior_sensitivity_note,
        },
    }


def _build_method_comparison(
    method_evaluations: dict[str, dict],
    prior_ablation_summary: dict,
) -> dict:
    comparison_payload = {
        method_name: evaluation["comparison_entry"]
        for method_name, evaluation in method_evaluations.items()
    }
    ranking = sorted(
        (
            (
                method_name,
                entry["mean_evaluated_full_spectrum_normalized_rmse"]
                + entry["cross_angle_thickness_std_um"] / RELIABILITY_THICKNESS_STD_THRESHOLD_UM
                + (5.0 if entry["status"] != "stable" else 0.0),
            )
            for method_name, entry in comparison_payload.items()
        ),
        key=lambda item: item[1],
    )

    official = method_evaluations[OFFICIAL_METHOD_NAME]
    fallback = method_evaluations[FALLBACK_METHOD_NAME]
    official_entry = official["comparison_entry"]
    fallback_entry = fallback["comparison_entry"]
    official_joint_fit = official["joint_fit"]
    official_period_summary = official["period_residual_summary"]
    anomaly_screening_gate_failed = any(
        item["excluded_fraction"] > ANOMALY_EXCLUDED_FRACTION_THRESHOLD
        for item in official["full_spectrum"]["full_spectrum_by_attachment"].values()
    )
    prior_dependence_gate_failed = prior_ablation_summary["prior_dependence_level"] != "stable"
    full_spectrum_gate_failed = (
        official_entry["mean_evaluated_full_spectrum_normalized_rmse"]
        > fallback_entry["mean_evaluated_full_spectrum_normalized_rmse"] * FULL_SPECTRUM_GATE_TOLERANCE_RATIO
    )

    baseline_gate_failures: list[str] = []
    if official_joint_fit["joint_fit_status"] != "ok":
        baseline_gate_failures.append("联合估计状态不是 ok")
    if official_joint_fit["refractive_index_hit_boundary"] or official_joint_fit["thickness_hit_boundary"]:
        baseline_gate_failures.append("联合估计命中物理边界")
    if official_period_summary["period_residual_rmse_cm_inv"] > RELIABILITY_RMSE_THRESHOLD:
        baseline_gate_failures.append("周期级残差超过阈值")
    if official_entry["cross_angle_thickness_std_um"] > RELIABILITY_THICKNESS_STD_THRESHOLD_UM:
        baseline_gate_failures.append("跨角度厚度一致性不足")

    gate_failures = list(baseline_gate_failures)
    if full_spectrum_gate_failed:
        gate_failures.append("正式评价全谱残差显著劣于 FFT fallback")
    if anomaly_screening_gate_failed:
        gate_failures.append("异常波段剔除比例超出阈值")
    if prior_dependence_gate_failed:
        gate_failures.append("prior 敏感性分析显示 n 仍受先验牵引")

    full_spectrum_sentence = (
        f"正式评价全谱残差支持 {OFFICIAL_METHOD_NAME}，其评价残差为 "
        f"{official_entry['mean_evaluated_full_spectrum_normalized_rmse']:.6f}，"
        f"未显著劣于 {FALLBACK_METHOD_NAME} 的 {fallback_entry['mean_evaluated_full_spectrum_normalized_rmse']:.6f}。"
        if not full_spectrum_gate_failed and not baseline_gate_failures
        else (
            f"正式评价全谱残差不支持 {OFFICIAL_METHOD_NAME}，其评价残差为 "
            f"{official_entry['mean_evaluated_full_spectrum_normalized_rmse']:.6f}，"
            f"相对 {FALLBACK_METHOD_NAME} 的 {fallback_entry['mean_evaluated_full_spectrum_normalized_rmse']:.6f} 未体现稳定优势。"
        )
    )
    anomaly_sentence = (
        "异常波段剔除后，各附件低可信波段占比未超阈值，正式评价区间保持稳定。"
        if not anomaly_screening_gate_failed
        else "异常波段剔除后，至少一个附件的低可信波段占比超过阈值，正式评价需要保守解释。"
    )
    prior_sentence = prior_ablation_summary["prior_sensitivity_note"]

    if gate_failures:
        recommended_method = FALLBACK_METHOD_NAME
        selection_reason = " ".join(
            [
                full_spectrum_sentence,
                anomaly_sentence,
                prior_sentence,
                f"{OFFICIAL_METHOD_NAME} 额外未通过门禁：{'；'.join(gate_failures)}，因此当前回退到 {FALLBACK_METHOD_NAME}。",
            ]
        )
    else:
        recommended_method = OFFICIAL_METHOD_NAME
        selection_reason = " ".join(
            [
                full_spectrum_sentence,
                anomaly_sentence,
                prior_sentence,
                f"因此当前继续采用 {OFFICIAL_METHOD_NAME}。",
            ]
        )

    return {
        **comparison_payload,
        "summary": {
            "official_method": OFFICIAL_METHOD_NAME,
            "fallback_method": FALLBACK_METHOD_NAME,
            "recommended_method": recommended_method,
            "selection_reason": selection_reason,
            "ranking_by_selection_score": [name for name, _ in ranking],
            "comparison_note": selection_reason,
        },
        "gate_flags": {
            "full_spectrum_gate_failed": full_spectrum_gate_failed,
            "anomaly_screening_gate_failed": anomaly_screening_gate_failed,
            "prior_dependence_gate_failed": prior_dependence_gate_failed,
        },
    }


def _build_failure_criteria(
    joint_fit: dict,
    residual_summary: dict,
    thickness_std_um: float,
    gate_flags: dict,
) -> dict:
    rmse_exceeds_threshold = residual_summary["period_residual_rmse_cm_inv"] > RELIABILITY_RMSE_THRESHOLD
    cross_angle_std_exceeds_threshold = thickness_std_um > RELIABILITY_THICKNESS_STD_THRESHOLD_UM
    full_spectrum_gate_failed = gate_flags["full_spectrum_gate_failed"]
    anomaly_screening_gate_failed = gate_flags["anomaly_screening_gate_failed"]
    prior_dependence_gate_failed = gate_flags["prior_dependence_gate_failed"]
    if (
        joint_fit["joint_fit_status"] != "ok"
        or joint_fit["refractive_index_hit_boundary"]
        or joint_fit["thickness_hit_boundary"]
    ):
        overall_reliability_level = "degraded"
    elif (
        rmse_exceeds_threshold
        or cross_angle_std_exceeds_threshold
        or full_spectrum_gate_failed
        or anomaly_screening_gate_failed
        or prior_dependence_gate_failed
    ):
        overall_reliability_level = "warning"
    else:
        overall_reliability_level = "stable"

    return {
        "joint_fit_status": joint_fit["joint_fit_status"],
        "refractive_index_hit_boundary": joint_fit["refractive_index_hit_boundary"],
        "thickness_hit_boundary": joint_fit["thickness_hit_boundary"],
        "rmse_exceeds_threshold": rmse_exceeds_threshold,
        "cross_angle_std_exceeds_threshold": cross_angle_std_exceeds_threshold,
        "full_spectrum_gate_failed": full_spectrum_gate_failed,
        "anomaly_screening_gate_failed": anomaly_screening_gate_failed,
        "prior_dependence_gate_failed": prior_dependence_gate_failed,
        "overall_reliability_level": overall_reliability_level,
    }


def _compose_reliability_note(
    failure_criteria: dict,
    residual_summary: dict,
    prior_ablation_summary: dict,
    method_comparison_summary: dict,
) -> str:
    overall_level = failure_criteria["overall_reliability_level"]
    if overall_level == "degraded":
        prefix = "当前结果存在退化风险。"
    elif overall_level == "warning":
        prefix = "当前结果可用，但仍需谨慎解释。"
    else:
        prefix = "当前结果总体稳定。"
    return " ".join(
        [
            prefix,
            method_comparison_summary["selection_reason"],
            residual_summary["full_spectrum_summary"]["screening_note"],
        ]
    )


def _save_spectrum_figure(
    figure_path: Path,
    x: np.ndarray,
    raw: np.ndarray,
    baseline: np.ndarray,
    oscillation: np.ndarray,
    peaks: np.ndarray,
    attachment_name: str,
) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    axes[0].plot(x, raw, label="raw", linewidth=1.0)
    axes[0].plot(x, baseline, label="baseline", linewidth=1.0)
    axes[0].set_ylabel("reflectance (%)")
    axes[0].set_title(f"{attachment_name} raw + baseline")
    axes[0].legend()

    axes[1].plot(x, oscillation, label="oscillation", linewidth=1.0)
    if len(peaks) > 0:
        axes[1].scatter(x[peaks], oscillation[peaks], label="peaks", color="tab:red", s=12)
    axes[1].set_xlabel("wavenumber (cm^-1)")
    axes[1].set_ylabel("detrended signal")
    axes[1].set_title(f"{attachment_name} detrended + peaks")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(figure_path, dpi=150)
    plt.close(fig)


def _save_fft_figure(
    figure_path: Path,
    freqs: np.ndarray,
    spectrum: np.ndarray,
    attachment_name: str,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(freqs, spectrum, linewidth=1.0)
    ax.set_xlabel("frequency (cycles / cm^-1)")
    ax.set_ylabel("amplitude")
    ax.set_title(f"{attachment_name} FFT spectrum")
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150)
    plt.close(fig)


def _build_synthetic_signal(
    angle_deg: float,
    thickness_um: float,
    refractive_index: float,
    *,
    noise_scale: float = 0.0,
    baseline_slope: float = 0.0,
    amplitude_decay: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    x = np.linspace(SYNTHETIC_WAVENUMBER_START, SYNTHETIC_WAVENUMBER_STOP, SYNTHETIC_NUM_POINTS)
    period_cm_inv = _predict_period_cm_inv(thickness_um, angle_deg, refractive_index)
    centered_x = x - float(np.mean(x))
    envelope = 1.0 - amplitude_decay * (x - SYNTHETIC_WAVENUMBER_START) / (SYNTHETIC_WAVENUMBER_STOP - SYNTHETIC_WAVENUMBER_START)
    baseline = 48.0 + baseline_slope * centered_x + 0.4 * np.cos(2.0 * math.pi * x / 650.0)
    oscillation = 5.5 * envelope * np.sin(2.0 * math.pi * x / period_cm_inv)
    noise = noise_scale * np.sin(0.37 * x) + noise_scale * 0.4 * np.cos(0.19 * x)
    y = baseline + oscillation + noise
    return x, y


def _build_synthetic_dual_angle_samples(
    thickness_um: float,
    refractive_index: float,
    difficulty: str = "easy",
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    configs = {
        "easy": {"noise_scale": 0.005, "baseline_slope": 0.0002, "amplitude_decay": 0.02},
        "medium": {"noise_scale": 0.08, "baseline_slope": 0.001, "amplitude_decay": 0.05},
        "hard": {"noise_scale": 0.18, "baseline_slope": 0.002, "amplitude_decay": 0.12},
    }
    if difficulty not in configs:
        raise ValueError(f"Unsupported difficulty: {difficulty}")
    config = configs[difficulty]
    return {
        f"{int(angle_deg)}deg": _build_synthetic_signal(
            angle_deg,
            thickness_um,
            refractive_index,
            noise_scale=config["noise_scale"],
            baseline_slope=config["baseline_slope"],
            amplitude_decay=config["amplitude_decay"],
        )
        for angle_deg in (10.0, 15.0)
    }


def _estimate_periods_for_signal(x: np.ndarray, raw: np.ndarray) -> dict:
    baseline = _fit_baseline(raw)
    oscillation = raw - baseline
    fft_period, freqs, spectrum = _estimate_fft_period(x, oscillation)
    peak_period, peaks = _estimate_peak_period(x, oscillation, fft_period)
    consensus_period = float(np.median([fft_period, peak_period]))
    return {
        "baseline": baseline,
        "oscillation": oscillation,
        "fft_period_cm_inv": fft_period,
        "peak_period_cm_inv": peak_period,
        "consensus_period_cm_inv": consensus_period,
        "peak_count": int(len(peaks)),
        "freqs": freqs,
        "spectrum": spectrum,
    }


def _solve_joint_fit_from_signals(
    samples: list[tuple[float, np.ndarray, np.ndarray]],
) -> dict:
    period_estimations = []
    for angle_deg, x, raw in samples:
        estimation = _estimate_periods_for_signal(x, raw)
        period_estimations.append(
            {
                "angle_deg": angle_deg,
                **estimation,
            }
        )

    joint_fit = _solve_joint_thickness_and_refractive_index(
        [(item["angle_deg"], item["consensus_period_cm_inv"]) for item in period_estimations]
    )
    return {
        "period_estimations": period_estimations,
        "joint_fit": joint_fit,
    }


def solve_b_phase_one(problem_root: str | Path, outputs_dir: str | Path) -> dict:
    problem_root = Path(problem_root)
    outputs_dir = Path(outputs_dir)
    attachments_dir = problem_root / "附件"
    figures_dir = outputs_dir / "figures"
    tables_dir = outputs_dir / "tables"
    logs_dir = outputs_dir / "logs"
    figures_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    spectra_payload: dict[str, dict] = {}
    signal_payload: dict[str, dict[str, np.ndarray]] = {}
    figure_paths: list[str] = []

    for attachment_name in ("附件1.xlsx", "附件2.xlsx"):
        angle_deg = ANGLE_BY_FILE[attachment_name]
        x, raw = _read_xlsx_two_columns(attachments_dir / attachment_name)
        estimation = _estimate_periods_for_signal(x, raw)
        baseline = estimation["baseline"]
        oscillation = estimation["oscillation"]
        fft_period = estimation["fft_period_cm_inv"]
        peak_period = estimation["peak_period_cm_inv"]
        consensus_period = estimation["consensus_period_cm_inv"]
        freqs = estimation["freqs"]
        spectrum = estimation["spectrum"]
        peaks = estimation["peak_count"]

        spectrum_figure = figures_dir / f"{attachment_name.replace('.xlsx', '')}_spectrum.png"
        fft_figure = figures_dir / f"{attachment_name.replace('.xlsx', '')}_fft.png"
        peak_indices = _estimate_peak_period(x, oscillation, fft_period)[1]
        _save_spectrum_figure(spectrum_figure, x, raw, baseline, oscillation, peak_indices, attachment_name)
        _save_fft_figure(fft_figure, freqs, spectrum, attachment_name)
        figure_paths.extend([str(spectrum_figure), str(fft_figure)])

        attachment_key = attachment_name.replace(".xlsx", "").lower()
        signal_payload[attachment_key] = {
            "x": x,
            "raw": raw,
            "oscillation": oscillation,
            "angle_deg": angle_deg,
        }
        spectra_payload[attachment_key] = {
            "attachment_name": attachment_name,
            "angle_deg": angle_deg,
            "period_cm_inv": consensus_period,
            "peak_period_cm_inv": peak_period,
            "fft_period_cm_inv": fft_period,
            "peak_count": int(peaks),
        }

    method_configs = {
        FALLBACK_METHOD_NAME: {
            "period_source": "fft_period_cm_inv",
            "comparison_note": "仅使用 FFT 周期估计。",
            "selection_role": "fallback_method",
        },
        SUPPORTING_COMPARATOR_NAME: {
            "period_source": "peak_period_cm_inv",
            "comparison_note": "仅使用峰值周期估计。",
            "selection_role": "supporting_comparator",
        },
        OFFICIAL_METHOD_NAME: {
            "period_source": "period_cm_inv",
            "comparison_note": "使用峰值法与 FFT 的共识周期。",
            "selection_role": "official_method",
        },
    }
    base_method_evaluations = {
        method_name: _build_method_evaluation(method_name, config, spectra_payload, signal_payload)
        for method_name, config in method_configs.items()
    }

    official_full_spectrum_all_point = base_method_evaluations[OFFICIAL_METHOD_NAME]["full_spectrum"]
    screening = _build_uniform_screening_masks_from_official(signal_payload, official_full_spectrum_all_point)
    method_evaluations = {
        method_name: _build_method_evaluation(
            method_name,
            config,
            spectra_payload,
            signal_payload,
            exclusion_masks=screening["exclusion_masks"],
        )
        for method_name, config in method_configs.items()
    }

    official_angle_period_pairs = [
        (spectrum["angle_deg"], spectrum["period_cm_inv"])
        for spectrum in spectra_payload.values()
    ]
    official_joint_fit = method_evaluations[OFFICIAL_METHOD_NAME]["joint_fit"]
    sensitivity_summary = _build_sensitivity_summary(
        angle_period_pairs=official_angle_period_pairs,
        thickness_um=official_joint_fit["estimated_thickness_um"],
        refractive_index=official_joint_fit["estimated_refractive_index"],
    )
    prior_ablation = _build_prior_ablation_summary(
        signal_payload,
        official_angle_period_pairs,
        screening["exclusion_masks"],
    )
    sensitivity_summary["prior_ablation"] = prior_ablation

    method_comparison = _build_method_comparison(
        method_evaluations,
        prior_ablation["summary"],
    )
    selected_method_name = method_comparison["summary"]["recommended_method"]
    selected_method = method_evaluations[selected_method_name]
    residual_summary = {
        **selected_method["period_residual_summary"],
        **selected_method["proxy_summary"],
        **selected_method["full_spectrum"],
    }
    residual_summary.pop("diagnostics", None)
    failure_criteria = _build_failure_criteria(
        joint_fit=selected_method["joint_fit"],
        residual_summary=residual_summary,
        thickness_std_um=selected_method["cross_angle_thickness_std_um"],
        gate_flags=method_comparison["gate_flags"],
    )
    reliability_note = _compose_reliability_note(
        failure_criteria=failure_criteria,
        residual_summary=residual_summary,
        prior_ablation_summary=prior_ablation["summary"],
        method_comparison_summary=method_comparison["summary"],
    )

    selected_period_source = method_configs[selected_method_name]["period_source"]
    for attachment_key, spectrum in spectra_payload.items():
        thickness_um = _period_to_thickness_um(
            spectrum[selected_period_source],
            angle_deg=spectrum["angle_deg"],
            refractive_index=selected_method["joint_fit"]["estimated_refractive_index"],
        )
        spectrum["estimated_thickness_um"] = thickness_um
        spectrum["estimated_thickness_um_at_joint_n"] = thickness_um

    solver_log = logs_dir / "solver.log"
    solver_log.write_text(
        (
            f"{DEFAULT_SOLVER_STRATEGY} executed\n"
            f"estimated_thickness_um={selected_method['estimated_thickness_um']:.6f}\n"
            f"estimated_refractive_index={selected_method['joint_fit']['estimated_refractive_index']:.6f}\n"
            f"joint_fit_rmse_cm_inv={residual_summary['period_residual_rmse_cm_inv']:.6f}\n"
            f"max_abs_period_residual_cm_inv={residual_summary['max_abs_period_residual_cm_inv']:.6f}\n"
            f"proxy_oscillation_mean_rmse={residual_summary['proxy_oscillation_mean_rmse']:.6f}\n"
            f"proxy_oscillation_mean_normalized_rmse={residual_summary['proxy_oscillation_mean_normalized_rmse']:.6f}\n"
            f"mean_all_point_normalized_rmse={residual_summary['full_spectrum_summary']['mean_all_point_normalized_rmse']:.6f}\n"
            f"mean_evaluated_normalized_rmse={residual_summary['full_spectrum_summary']['mean_evaluated_normalized_rmse']:.6f}\n"
            f"refractive_index_hit_boundary={selected_method['joint_fit']['refractive_index_hit_boundary']}\n"
            f"thickness_hit_boundary={selected_method['joint_fit']['thickness_hit_boundary']}\n"
            f"joint_fit_status={selected_method['joint_fit']['joint_fit_status']}\n"
            f"official_method={method_comparison['summary']['official_method']}\n"
            f"fallback_method={method_comparison['summary']['fallback_method']}\n"
            f"recommended_method={method_comparison['summary']['recommended_method']}\n"
            f"selection_reason={method_comparison['summary']['selection_reason']}\n"
            f"method_comparison_ranking={','.join(method_comparison['summary']['ranking_by_selection_score'])}\n"
            f"sensitivity_note={sensitivity_summary['summary']['sensitivity_note']}\n"
            f"prior_sensitivity_note={prior_ablation['summary']['prior_sensitivity_note']}\n"
            f"overall_reliability_level={failure_criteria['overall_reliability_level']}\n"
            f"optimization_message={selected_method['joint_fit']['optimization_message']}\n"
        ),
        encoding="utf-8",
    )

    method_comparison.pop("gate_flags", None)
    return {
        "problem_id": "2025-B",
        "status": "baseline_solver_completed",
        "summary": {
            "solver_strategy": DEFAULT_SOLVER_STRATEGY,
            "estimated_thickness_um": round(selected_method["estimated_thickness_um"], 6),
            "estimated_refractive_index": round(selected_method["joint_fit"]["estimated_refractive_index"], 6),
            "thickness_std_um": round(selected_method["cross_angle_thickness_std_um"], 6),
            "official_method": method_comparison["summary"]["official_method"],
            "fallback_method": method_comparison["summary"]["fallback_method"],
            "recommended_method": method_comparison["summary"]["recommended_method"],
            "selection_reason": method_comparison["summary"]["selection_reason"],
            "reliability_note": reliability_note,
            "joint_fit_rmse_cm_inv": residual_summary["period_residual_rmse_cm_inv"],
            "refractive_index_prior_center": REFRACTIVE_INDEX_PRIOR_CENTER,
            "refractive_index_hit_boundary": selected_method["joint_fit"]["refractive_index_hit_boundary"],
            "thickness_hit_boundary": selected_method["joint_fit"]["thickness_hit_boundary"],
            "joint_fit_status": selected_method["joint_fit"]["joint_fit_status"],
        },
        "reliability": {
            "residuals": residual_summary,
            "sensitivity": sensitivity_summary,
            "method_comparison": method_comparison,
            "failure_criteria": failure_criteria,
        },
        "spectra": spectra_payload,
        "figures": figure_paths,
        "tables": [],
        "logs": [str(solver_log)],
        "subproblems": [
            {
                "problem_id": "1",
                "status": "completed",
                "model_note": "采用有效常数折射率下的单次反射透射干涉联合估计模型。",
            },
            {
                "problem_id": "2",
                "status": "completed",
                "algorithm_note": "采用峰值法与 FFT 组合的周期估计，并在物理边界约束下联合估计厚度与有效折射率。",
            },
        ],
    }
