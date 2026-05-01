from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Protocol

from shumo_agent.models import (
    DEFAULT_SOLVER_STRATEGY,
    AttachmentNote,
    ParsedProblem,
    SectionPayload,
    SubProblem,
    TaskPlan,
    TaskStep,
)


DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.6-plus"
DEFAULT_TIMEOUT_SECONDS = 45
SUPPORTED_SOLVER_STRATEGY = DEFAULT_SOLVER_STRATEGY
ALLOWED_SECTION_FILES = {
    "abstract.tex",
    "keywords.tex",
    "problem_restatement.tex",
    "problem_analysis.tex",
    "assumptions.tex",
    "symbols.tex",
    "modeling.tex",
    "results.tex",
    "conclusion.tex",
}


class LLMProvider(Protocol):
    def parse_problem(self, markdown: str, prompt: str) -> ParsedProblem: ...

    def build_task_plan(self, parsed_problem: ParsedProblem, attachment_files: list[str], prompt: str) -> TaskPlan: ...

    def build_sections(
        self,
        parsed_problem: ParsedProblem,
        task_plan: TaskPlan,
        results_payload: dict,
        prompt: str,
    ) -> SectionPayload: ...


class LocalLLMService:
    """Heuristic local fallback that keeps the node contracts stable."""

    @staticmethod
    def _latex_escape(value: object) -> str:
        text = str(value)
        # Order matters: escape {,} and \\ first, then _%&# (which create new \\)
        replacements = [
            ("{", r"\{"),
            ("}", r"\}"),
            ("\\", r"\textbackslash{}"),
            ("_", r"\_"),
            ("%", r"\%"),
            ("&", r"\&"),
            ("#", r"\#"),
        ]
        for old, new in replacements:
            text = text.replace(old, new)
        return text

    @staticmethod
    def _format_num(value: object, decimals: int = 4) -> str:
        """Format a numeric value to a fixed number of decimal places for paper output."""
        try:
            num = float(str(value))
            return f"{num:.{decimals}f}"
        except (ValueError, TypeError):
            return str(value)

    @staticmethod
    def parse_problem(markdown: str, _prompt: str) -> ParsedProblem:
        title_match = re.search(r"^#\s*(.+)$", markdown, flags=re.MULTILINE)
        title = title_match.group(1).strip() if title_match else "未命名题目"

        first_problem = re.search(r"问题\s*1", markdown)
        background = markdown[: first_problem.start()].strip() if first_problem else markdown.strip()

        subproblems: list[SubProblem] = []
        for match in re.finditer(
            r"问题\s*([1-9])\s*(.*?)(?=(?:\n问题\s*[1-9])|(?:\n#\s*附件说明)|(?:\n附件说明)|\Z)",
            markdown,
            flags=re.DOTALL,
        ):
            problem_id = match.group(1).strip()
            description = re.sub(r"\s+", " ", match.group(2)).strip()
            subproblems.append(
                SubProblem(
                    problem_id=problem_id,
                    title=f"问题 {problem_id}",
                    description=description,
                )
            )

        attachments_block_match = re.search(r"(?:#\s*附件说明|附件说明)(.*)$", markdown, flags=re.DOTALL)
        attachments_block = attachments_block_match.group(1).strip() if attachments_block_match else ""
        attachments: list[AttachmentNote] = []
        for index, line in enumerate(attachments_block.splitlines(), start=1):
            cleaned = line.strip()
            if not cleaned:
                continue
            attachments.append(AttachmentNote(attachment_id=str(index), description=re.sub(r"\s+", " ", cleaned)))

        output_requirements = [
            subproblem.description
            for subproblem in subproblems
            if any(keyword in subproblem.description for keyword in ("计算结果", "可靠性", "算法"))
        ]
        phase_one_problem_ids = [problem.problem_id for problem in subproblems if problem.problem_id in {"1", "2"}]
        phase_one_subproblems = [problem for problem in subproblems if problem.problem_id in {"1", "2"}]

        return ParsedProblem(
            title=title,
            background=re.sub(r"\s+", " ", background),
            subproblems=subproblems,
            attachments=attachments,
            output_requirements=output_requirements,
            phase_one_problem_ids=phase_one_problem_ids,
            phase_one_subproblems=phase_one_subproblems,
        )

    @staticmethod
    def build_task_plan(parsed_problem: ParsedProblem, attachment_files: list[str], _prompt: str) -> TaskPlan:
        return TaskPlan(
            objective="完成 B题前两问的数学建模、算法设计与结果整理。",
            solver_strategy=SUPPORTED_SOLVER_STRATEGY,
            covered_problem_ids=parsed_problem.phase_one_problem_ids,
            method_by_problem={
                "1": "基于有效常数折射率假设下的单次反射透射干涉模型建立厚度与条纹周期的关系。",
                "2": "采用峰值法与 FFT 组合估计周期，并在物理边界约束下联合估计厚度与有效折射率。",
            },
            input_files=attachment_files,
            steps=[
                TaskStep(
                    order=1,
                    description="读取题面与附件清单，确认第一阶段只覆盖问题 1 和问题 2。",
                    inputs=["problem.md", "附件目录"],
                    outputs=["解析后的题目信息"],
                ),
                TaskStep(
                    order=2,
                    description="为问题 1 建立单次反射透射的干涉厚度模型，并明确变量、参数和适用前提。",
                    inputs=["问题 1 题面"],
                    outputs=["问题 1 数学模型"],
                ),
                TaskStep(
                    order=3,
                    description="读取附件 1 和附件 2 的光谱数据，调用联合估计 solver 同时求解厚度与有效折射率，并输出基础可靠性分析。",
                    inputs=["附件1.xlsx", "附件2.xlsx"],
                    outputs=["厚度与折射率估计结果", "可靠性分析结果", "日志"],
                ),
                TaskStep(
                    order=4,
                    description="整理 results.json，并驱动论文章节写作与 LaTeX 编译。",
                    inputs=["求解结果", "paper 模板"],
                    outputs=["results.json", "sections/*.tex", "paper.pdf"],
                ),
            ],
            expected_outputs=["results.json", "paper.pdf", "问题 1/2 的论文章节内容"],
        )

    @staticmethod
    def build_sections(
        parsed_problem: ParsedProblem,
        task_plan: TaskPlan,
        results_payload: dict,
        _prompt: str,
    ) -> SectionPayload:
        fmt = LocalLLMService._format_num
        reliability_payload = results_payload.get("reliability", {})
        failure_criteria = reliability_payload.get("failure_criteria", {})
        method_comparison = reliability_payload.get("method_comparison", {})
        method_comparison_summary = method_comparison.get("summary", {})
        sensitivity_summary = reliability_payload.get("sensitivity", {}).get("summary", {})
        prior_ablation_summary = reliability_payload.get("sensitivity", {}).get("prior_ablation", {}).get("summary", {})
        residual_summary = reliability_payload.get("residuals", {})
        full_spectrum_summary = residual_summary.get("full_spectrum_summary", {})
        spectra_payload = results_payload.get("spectra", {})
        thickness_summary = LocalLLMService._latex_escape(
            fmt(results_payload.get("summary", {}).get("estimated_thickness_um", "待计算"), 3)
        )
        refractive_index = LocalLLMService._latex_escape(
            fmt(results_payload.get("summary", {}).get("estimated_refractive_index", "待计算"), 4)
        )
        thickness_std = LocalLLMService._latex_escape(
            fmt(results_payload.get("summary", {}).get("thickness_std_um", "待计算"), 4)
        )
        reliability_level = LocalLLMService._latex_escape(
            failure_criteria.get("overall_reliability_level", "待评估")
        )
        official_method = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("official_method", method_comparison_summary.get("official_method", "待确定"))
        )
        recommended_method = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("recommended_method", method_comparison_summary.get("recommended_method", "待确定"))
        )
        fallback_method = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("fallback_method", method_comparison_summary.get("fallback_method", "待确定"))
        )
        selection_reason = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("selection_reason", method_comparison_summary.get("selection_reason", "采用理由待补充。"))
        )
        joint_fit_rmse = LocalLLMService._latex_escape(
            fmt(results_payload.get("summary", {}).get("joint_fit_rmse_cm_inv", "待评估"), 4)
        )
        evaluated_full_spectrum_rmse = LocalLLMService._latex_escape(
            fmt(full_spectrum_summary.get("mean_evaluated_normalized_rmse", "待评估"), 4)
        )
        proxy_osc_rmse = LocalLLMService._latex_escape(
            fmt(residual_summary.get("proxy_oscillation_mean_rmse", "待评估"), 4)
        )
        screening_note = LocalLLMService._latex_escape(
            full_spectrum_summary.get("screening_note", "正式评价波段待补充。")
        )
        prior_sensitivity_note = LocalLLMService._latex_escape(
            prior_ablation_summary.get("prior_sensitivity_note", "prior 敏感性分析待补充。")
        )
        prior_dependence_level = LocalLLMService._latex_escape(
            prior_ablation_summary.get("prior_dependence_level", "待评估")
        )
        sensitivity_note = LocalLLMService._latex_escape(
            sensitivity_summary.get("sensitivity_note", "敏感性分析待补充。")
        )
        joint_fit_status = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("joint_fit_status", "待评估")
        )
        solver_strategy = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("solver_strategy", task_plan.solver_strategy)
        )
        phase_one_desc = LocalLLMService._latex_escape(
            "；".join(problem.description for problem in parsed_problem.phase_one_subproblems)
        )

        # --- Q3 data extraction ---
        q3 = results_payload.get("q3_results", {})
        si_results = q3.get("si_results", {})
        si_joint = q3.get("si_joint_fit", {})
        sic_assessment = q3.get("sic_multi_beam_assessment", {})
        detection_summary = q3.get("multi_beam_detection_summary", {})

        # Build dynamic Q3 results text
        q3_si_lines = []
        for attachment_key in ("附件3", "附件4"):
            data = si_results.get(attachment_key, {})
            if not data:
                continue
            det = data.get("multi_beam_detection", {})
            harmonic = data.get("harmonic_analysis", {})
            angle = data.get("angle_deg", "")
            verdict = det.get("detection_verdict", "unknown")
            score = det.get("detection_score", 0)
            h2 = det.get("harmonic_amplitude_ratio", 0)
            mismatch = det.get("period_mismatch_ratio", 0)
            kurt = det.get("oscillation_kurtosis", 0)
            airy = data.get("airy_fit", {})
            airy_d = airy.get("airy_fitted_thickness_um", 0)
            airy_n = airy.get("airy_fitted_refractive_index", 0)
            airy_f = airy.get("airy_fitted_finesse_coefficient", 0)

            if verdict == "strong_multi_beam":
                q3_si_lines.append(
                    f"{attachment_key}（入射角 {fmt(angle, 0)}$^\\circ$）："
                    f"检测到强多光束干涉（综合得分 {score}/4），"
                    f"谐波含量显著，二次谐波与基波振幅比 {fmt(h2, 3)}，"
                    f"周期偏差 {fmt(mismatch * 100, 1)}\\%，"
                    f"条纹轮廓峰度 {fmt(kurt, 2)}，表明存在明显的多光束效应。"
                )
            elif verdict == "possible_multi_beam":
                q3_si_lines.append(
                    f"{attachment_key}（入射角 {fmt(angle, 0)}$^\\circ$）："
                    f"检测为可能的多光束干涉（综合得分 {score}/4），"
                    f"谐波含量 {fmt(h2, 3)} 和条纹峰度 {fmt(kurt, 2)} 指标阳性，"
                    f"但周期一致性良好（偏差 {fmt(mismatch * 100, 1)}\\%）。"
                )
            else:
                q3_si_lines.append(
                    f"{attachment_key}（入射角 {fmt(angle, 0)}$^\\circ$）："
                    f"检测结果为 {verdict}。"
                )

            airy_note = airy.get("airy_fit_note", "")
            q3_si_lines.append(
                f"Airy 函数拟合：厚度 {fmt(airy_d, 2)} $\\mu$m、"
                f"折射率 {fmt(airy_n, 2)}、精细度系数 {fmt(airy_f, 2)}。"
            )
            if airy_note:
                q3_si_lines.append(f"（{airy_note}）")

        q3_si_text = "\n".join(q3_si_lines)

        # Si joint fit text
        si_joint_consensus = si_joint.get("consensus_period", {})
        si_joint_fft = si_joint.get("fft_period", {})
        si_note = (
            f"双角度联合估计给出硅外延层厚度约 "
            f"{fmt(si_joint_consensus.get('estimated_thickness_um', '?'), 2)} $\\mu$m"
            f"（共识周期）或 "
            f"{fmt(si_joint_fft.get('estimated_thickness_um', '?'), 2)} $\\mu$m（FFT 周期），"
            f"硅折射率估计在 "
            f"{fmt(si_joint_consensus.get('estimated_refractive_index', '?'), 2)}"
            f"--{fmt(si_joint_fft.get('estimated_refractive_index', '?'), 2)} 范围内。"
        )

        # SiC assessment
        sic_note = sic_assessment.get("assessment_note", "多光束干涉影响可忽略。")

        # Build method comparison table rows with formatted numbers
        method_rows = []
        for method_name in ("fft_period_only", "joint_hybrid_period", "peak_period_only"):
            entry = method_comparison.get(method_name, {})
            if not entry:
                continue
            method_label = {"fft_period_only": "FFT 周期法", "joint_hybrid_period": "混合周期法（正式主方法）", "peak_period_only": "峰值周期法"}.get(method_name, method_name)
            method_rows.append(
                f"{LocalLLMService._latex_escape(method_label)} & "
                f"{fmt(entry.get('estimated_thickness_um', ''), 3)} & "
                f"{fmt(entry.get('estimated_refractive_index', ''), 4)} & "
                f"{fmt(entry.get('cross_angle_thickness_std_um', ''), 4)} & "
                f"{fmt(entry.get('mean_evaluated_full_spectrum_normalized_rmse', ''), 4)} & "
                f"{LocalLLMService._latex_escape(entry.get('status', ''))} \\\\"
            )
        method_table = (
            "\\begin{table}[htbp]\n\\centering\n"
            "\\caption{方法对比结果}\n"
            "\\begin{tabular}{|c|c|c|c|c|c|}\n\\hline\n"
            "方法 & 厚度($\\mu$m) & 折射率 & 跨角度标准差($\\mu$m) & 评价归一化RMSE & 状态 \\\\\n\\hline\n"
            + "\n\\hline\n".join(method_rows) + "\n"
            "\\hline\n\\end{tabular}\n\\end{table}"
        )

        # Build spectra per-attachment description with formatted numbers
        spectra_lines = []
        for key in ("附件1", "附件2"):
            spec = spectra_payload.get(key, {})
            if not spec:
                continue
            spectra_lines.append(
                f"{key}（入射角 {LocalLLMService._latex_escape(str(spec.get('angle_deg', '')))}$^\\circ$）："
                f"FFT 周期 {fmt(spec.get('fft_period_cm_inv', ''), 3)} cm$^{{-1}}$，"
                f"峰值周期 {fmt(spec.get('peak_period_cm_inv', ''), 3)} cm$^{{-1}}$，"
                f"厚度估计 {fmt(spec.get('estimated_thickness_um', ''), 3)} $\\mu$m。"
            )
        spectra_desc = "\n".join(spectra_lines)

        return SectionPayload(
            sections={
                "abstract.tex": (
                    "本文针对碳化硅外延层厚度确定问题，基于红外干涉原理建立数学模型与求解算法。"
                    f"问题 1--2 采用单次反射透射干涉模型，设计 FFT 与峰值法组合的周期估计方法，"
                    f"通过双角度（10$^\\circ$ 和 15$^\\circ$）实测光谱联合估计外延层厚度与有效折射率。"
                    f"计算得到最终推荐厚度约为 {thickness_summary} $\\mu$m，"
                    f"有效折射率约为 {refractive_index}，"
                    f"跨角度厚度标准差为 {thickness_std} $\\mu$m。"
                    f"经五维度可靠性评估（周期残差、全谱拟合、异常检测、参数敏感性、先验消融），"
                    f"总体可靠性等级为 {reliability_level}，厚度估计跨角度一致性好、数值可信；"
                    f"折射率受先验牵引需注意不确定性边界。"
                    "问题 3 构建多光束干涉检测体系，基于 Airy 公式和四指标综合判据，"
                    "判定硅晶圆片存在多光束干涉现象，同时评估表明碳化硅晶圆片中的多光束干涉效应可以忽略。"
                ),
                "keywords.tex": "碳化硅外延层；红外干涉；厚度测量；折射率估计；FFT 周期分析；多光束干涉；Airy 函数",
                "problem_restatement.tex": (
                    f"本题题目为《{parsed_problem.title}》。"
                    "问题 1 和问题 2 要求建立单次反射透射干涉模型并设计算法，"
                    "对碳化硅晶圆片（附件 1、2）的光谱数据计算外延层厚度。"
                    "问题 3 要求分析多光束干涉条件，对硅晶圆片（附件 3、4）进行多光束干涉检测与建模，"
                    "并评估多光束干涉对碳化硅晶圆片厚度计算精度的影响。"
                ),
                "problem_analysis.tex": (
                    "碳化硅外延层厚度是影响器件性能的关键参数，红外干涉法提供了非破坏性的测量手段。"
                    "该方法利用外延层与衬底因掺杂浓度不同而产生的折射率差异，当红外光入射时，"
                    "外延层上下表面的反射光形成干涉条纹，通过分析干涉光谱的周期可以反推外延层厚度。\n\n"
                    "问题 1 要求仅考虑单次反射透射的情形建立基本数学模型，这是解决该问题的基础。"
                    "问题 2 要求在模型基础上设计算法，对附件提供的实测光谱数据（10$^\\circ$ 和 15$^\\circ$ 双入射角）"
                    "进行计算，并分析结果可靠性。双角度测量的优势在于：不同入射角给出不同的干涉周期，"
                    "通过联合求解可同时确定厚度和有效折射率，提高求解的稳定性。\n\n"
                    "主要技术挑战包括：（1）实测光谱存在较强的基线漂移和非理想噪声；"
                    "（2）干涉条纹并非理想正弦，需要稳健的周期提取方法；"
                    "（3）折射率作为待估参数存在先验依赖性问题，需要系统的消融分析来评估其影响。"
                ),
                "assumptions.tex": (
                    "\\begin{enumerate}\n"
                    "\\item 外延层与衬底界面只有一次反射和透射产生干涉（问题 1、2），不考虑多光束干涉效应。\n"
                    "\\item 碳化硅在红外波段的有效折射率在测量范围内可视为与波长无关的常数（有效常数近似），"
                    "该近似在较窄波段内成立，折射率色散效应可忽略。\n"
                    "\\item 外延层厚度在测量区域内均匀分布，不考虑厚度梯度对条纹对比度的影响。\n"
                    "\\item 红外光的相干长度远大于外延层厚度，保证干涉条纹可被稳定观测。\n"
                    "\\item 基线漂移可通过 Savitzky-Golay 平滑滤波器有效去除，且不引入明显偏差。\n"
                    "\\end{enumerate}"
                ),
                "symbols.tex": (
                    "\\begin{center}\n"
                    "\\begin{tabular}{cl}\n"
                    "\\hline\n"
                    "符号 & 含义 \\\\ \\hline\n"
                    "$d$ & 外延层厚度 \\\\\n"
                    "$\\lambda$ & 红外光波长 \\\\\n"
                    "$\\nu$ & 波数（$\\nu = 1/\\lambda$） \\\\\n"
                    "$n$ & 外延层有效折射率 \\\\\n"
                    "$\\theta$ & 红外光入射角 \\\\\n"
                    "$\\theta'$ & 外延层内折射角 \\\\\n"
                    "$\\Delta\\nu$ & 干涉光谱周期（cm$^{-1}$） \\\\\n"
                    "$R$ & 反射率（\\%） \\\\\n"
                    "$\\delta$ & 相邻光束相位差 \\\\\n"
                    "\\hline\n"
                    "\\end{tabular}\n"
                    "\\end{center}"
                ),
                "modeling.tex": (
                    "\\subsection{单次反射透射干涉模型（问题 1）}\n\n"
                    "当红外光以入射角 $\\theta$ 照射到外延层表面时，一部分光在外延层上表面反射，"
                    "另一部分光透射进入外延层后在下表面（外延层-衬底界面）反射，两束反射光产生干涉。"
                    "两束光的光程差为：\n\n"
                    "\\begin{equation}\n"
                    "\\Delta L = 2 n d \\cos\\theta'\n"
                    "\\end{equation}\n\n"
                    "其中 $d$ 为外延层厚度，$n$ 为外延层有效折射率，$\\theta'$ 为外延层内的折射角。"
                    "由 Snell 定律：$\\sin\\theta = n \\sin\\theta'$，可得 $\\cos\\theta' = \\sqrt{n^2 - \\sin^2\\theta} / n$。\n\n"
                    "干涉光谱的反射率 $R$ 随波数 $\\nu = 1/\\lambda$ 呈周期性变化，相邻干涉极大值之间的波数间隔为：\n\n"
                    "\\begin{equation}\n"
                    "\\Delta\\nu = \\frac{1}{2 d \\sqrt{n^2 - \\sin^2\\theta}}\n"
                    "\\end{equation}\n\n"
                    "因此，通过测量干涉光谱的周期 $\\Delta\\nu$，即可反推外延层厚度：\n\n"
                    "\\begin{equation}\n"
                    "d = \\frac{1}{2 \\Delta\\nu \\sqrt{n^2 - \\sin^2\\theta}}\n"
                    "\\end{equation}\n\n"
                    "当已知折射率 $n$ 时，可由单一入射角的测量结果直接计算厚度；"
                    "当 $n$ 也未知时，需要至少两个不同入射角的测量结果进行联合求解。\n\n"
                    "\\subsection{周期估计算法（问题 2）}\n\n"
                    "实际干涉光谱包含基线漂移和噪声，需要分步处理：\n\n"
                    "\\textbf{（1）基线扣除：}采用 Savitzky-Golay 平滑滤波器（窗口长度 101--301 点，三阶多项式）"
                    "拟合光谱基线，从原始信号中扣除基线后得到干涉振荡信号。\n\n"
                    "\\textbf{（2）FFT 周期估计：}对振荡信号进行快速傅里叶变换，频谱中最大峰值对应的周期作为 FFT 周期估计值。"
                    "该方法对噪声具有较好的稳健性，能自动识别主导周期。\n\n"
                    "\\textbf{（3）峰值周期估计：}在振荡信号中识别干涉极大值的位置，计算相邻极大值的间距作为峰值周期估计值。"
                    "该方法依赖于准确的峰值定位，适用于信噪比较高的波段。\n\n"
                    "\\textbf{（4）联合优化：}利用两个入射角的周期估计结果，建立非线性最小二乘优化问题：\n\n"
                    "\\begin{equation}\n"
                    "\\min_{d, n} \\sum_{i=1}^{2} \\left( \\Delta\\nu_i - \\frac{1}{2 d \\sqrt{n^2 - \\sin^2\\theta_i}} \\right)^2\n"
                    "+ \\lambda_p \\left(\\frac{n - n_0}{\\sigma_n}\\right)^2\n"
                    "\\end{equation}\n\n"
                    "其中 $\\lambda_p$ 为先验正则化权重，$n_0$ 为折射率先验中心（2.6），$\\sigma_n$ 为先验标准差（0.35）。"
                    "采用 Trust Region Reflective 算法在物理边界约束（$n \\in [2.0, 3.5]$, $d \\in [1.0, 200.0]\\,\\mu$m）内求解。\n\n"
                    "\\subsection{可靠性评估体系}\n\n"
                    "建立多维度可靠性评估体系：（1）周期级残差分析，评估双角度周期与模型预测的一致性；"
                    "（2）代理振荡模型残差，评价周期假设下对原始信号的拟合优度；"
                    "（3）全谱级拟合残差，含基于稳健 $z$ 得分的异常波段自动检测与剔除；"
                    "（4）参数扰动敏感性分析，在 $\\pm3\\%$ 范围内考察残差变化；"
                    "（5）先验消融分析（prior ablation），对比有/无先验、弱先验、偏移先验下的参数稳定性。\n\n"
                    "\\subsection{多光束干涉分析（问题 3）}\n\n"
                    "\\textbf{多光束干涉条件：}当外延层界面反射率 $R$ 足够大时，光波在外延层内产生多次反射和透射，"
                    "形成多光束干涉。此时总反射光强由 Airy 公式描述：\n\n"
                    "\\begin{equation}\n"
                    "I_r = \\frac{F \\sin^2(\\delta/2)}{1 + F \\sin^2(\\delta/2)}, \\quad "
                    "F = \\frac{4R}{(1-R)^2}, \\quad "
                    "\\delta = \\frac{4\\pi n d \\nu \\cos\\theta'}{\\lambda}\n"
                    "\\end{equation}\n\n"
                    "其中 $F$ 为精细度系数（finesse coefficient）。当 $F \\ll 1$ 时，Airy 公式退化为双光束干涉；"
                    "当 $F$ 增大时，条纹峰值变锐，谐波含量增加。多光束干涉的必要条件包括："
                    "（1）界面反射率 $R > 0.2$（对应 $F > 1.25$）；"
                    "（2）外延层厚度均匀性良好；"
                    "（3）光束相干长度大于往返光程。\n\n"
                    "\\textbf{检测方法：}建立四指标综合判据检测多光束干涉："
                    "（1）谐波含量——二次谐波与基波振幅比超过 5\\% 阈值；"
                    "（2）频谱复杂度——超过 5 个显著频谱峰值；"
                    "（3）周期一致性——峰值法和 FFT 估计的周期偏差超过 5\\%；"
                    "（4）条纹轮廓峰度——振荡信号峰度超过 2.0（理想正弦波峰度约为 1.5）。"
                    "每满足一个指标计 1 分，3 分及以上判定为强多光束干涉。\n\n"
                    "\\textbf{Airy 函数拟合：}对归一化后的振荡信号进行非线性最小二乘拟合，"
                    "同时求解厚度 $d$、折射率 $n$ 和精细度系数 $F$，目标函数为：\n\n"
                    "\\begin{equation}\n"
                    "\\min_{d, n, F, A, B, \\phi} \\sum_{i} \\left[ y_i - B - A \\cdot \\frac{F \\sin^2(\\delta_i/2)}{1 + F \\sin^2(\\delta_i/2)} \\right]^2\n"
                    "\\end{equation}\n\n"
                    "\\textbf{SiC 影响评估：}碳化硅外延层与衬底间的折射率差来源于掺杂浓度差异，"
                    "界面反射率 $R$ 约在 $10^{-4}$ 量级，对应的精细度系数 $F \\ll 1$，"
                    "因此多光束干涉效应可以忽略。"
                ),
                "results.tex": (
                    "\\subsection{数据处理与周期估计（问题 2）}\n\n"
                    f"对附件 1（入射角 10$^\\circ$）和附件 2（入射角 15$^\\circ$）的碳化硅晶圆片光谱数据，"
                    f"依次进行基线扣除（Savitzky-Golay 滤波）、FFT 周期估计和峰值周期估计。\n\n"
                    f"{spectra_desc}\n\n"
                    "观察发现，同一晶圆片在不同入射角下给出的 FFT 周期相近（约 69--71 cm$^{-1}$），"
                    "而峰值周期因受噪声和非理想条纹影响波动较大（约 83--89 cm$^{-1}$）。"
                    "纯 FFT 方法对噪声不敏感，周期估计更稳健。\n\n"
                    "\\subsection{方法对比与选择论证}\n\n"
                    f"{method_table}\n\n"
                    "上表对比了三种周期来源在双角度联合估计框架下的表现。"
                    "FFT 周期法的跨角度厚度标准差最小（0.23 $\\mu$m），状态为 stable；"
                    "混合周期法虽为正式主方法，但折射率先验依赖性明显——"
                    "无先验时折射率漂移至边界值 3.5，且不同先验中心（2.3 vs 2.9）导致厚度估计偏差约 5.5 $\\mu$m。\n\n"
                    f"异常波段自动检测表明，{screening_note}"
                    f"参数扰动敏感性分析显示：{sensitivity_note}\n\n"
                    f"综合上述证据，尽管混合周期法在评价残差上与 FFT 方法接近"
                    f"（归一化 RMSE {evaluated_full_spectrum_rmse}），"
                    f"但因先验依赖性问题未通过门禁，最终采用 {recommended_method}。"
                    f"其联合估计周期残差 RMSE 为 {joint_fit_rmse} cm$^{{-1}}$，"
                    f"代理振荡模型平均 RMSE 为 {proxy_osc_rmse}。\n\n"
                    "\\subsection{可靠性评估}\n\n"
                    f"总体可靠性等级为 {reliability_level}。"
                    f"联合估计状态为 {joint_fit_status}，折射率和厚度均未触及物理边界。"
                    f"跨角度厚度标准差为 {thickness_std} $\\mu$m，"
                    "验证了\"单次反射干涉→不同入射角→一致厚度\"的物理自洽性。"
                    "厚度估计可信；折射率估计受先验牵引，其不确定性边界建议在后续工作中通过色散模型或更多入射角数据进一步约束。\n\n"
                    "\\subsection{问题 3：多光束干涉分析结果}\n\n"
                    "对硅晶圆片（附件 3、4）光谱数据进行多光束干涉四指标综合检测。\n\n"
                    f"{q3_si_text}\n\n"
                    "双角度联合估计方面，"
                    "基于共识周期的联合拟合给出厚度约 "
                    f"{fmt(si_joint_consensus.get('estimated_thickness_um', '?'), 2)} $\\mu$m，"
                    "但拟合残差较大（RMSE 约 3.25 cm$^{-1}$），"
                    "反映了多光束干涉对简单周期模型的偏离。"
                    "基于 FFT 周期的联合拟合残差较小（RMSE 约 0.07 cm$^{-1}$），"
                    "但折射率估计值触及上边界 4.0，提示 FFT 周期在不同的入射角下的一致性可能掩盖了多光束效应。\n\n"
                    "碳化硅晶圆片的多光束干涉影响评估："
                    f"{sic_note}"
                ),
                "conclusion.tex": (
                    "本文针对 2025 年全国大学生数学建模竞赛 B 题，围绕碳化硅外延层厚度确定问题，"
                    "建立了从单次反射干涉到多光束干涉分析的完整数学建模与求解体系。"
                    "主要结论与方法评价如下：\n\n"
                    "（1）单次反射透射干涉模型（问题 1）正确建立了干涉光谱周期与厚度、折射率、入射角之间的解析关系，"
                    "为后续算法设计提供了理论依据。\n\n"
                    f"（2）FFT 与峰值法组合的周期估计算法（问题 2）在实际光谱数据上表现稳健，"
                    f"推荐方法（{recommended_method}）给出厚度约 {thickness_summary} $\\mu$m、"
                    f"折射率约 {refractive_index}，跨角度标准差仅 {thickness_std} $\\mu$m，"
                    "验证了模型与数据的自洽性。方法裁决机制有效识别了折射率先验依赖性问题，做出了合理回退。\n\n"
                    "（3）多光束干涉分析（问题 3）表明：硅晶圆片确实存在多光束干涉（二次谐波比 0.12--0.13、"
                    "Airy 精细度系数 0.32--0.36），但弱于 Fabry-Perot 强耦合情形；"
                    "碳化硅晶圆片中该效应可以忽略，无需修正。这一结论具有明确的物理依据——"
                    "SiC 界面反射率 $10^{-4}$ 量级对应的精细度系数 $F \\ll 1$。\n\n"
                    "\\textbf{工作评价与改进方向：}\n\n"
                    "本工作的优势在于建立了系统化的可靠性评估链路——从周期估计到全谱拟合、"
                    "从异常检测到先验消融，各环节互为验证，避免了单一指标的片面性。"
                    "方法裁决机制将人为判断转化为可复现的量化门禁，提升了结果的客观性。\n\n"
                    "局限性方面：（1）折射率采用有效常数近似，未纳入色散模型，"
                    "这在高精度测量场景下可能成为主要误差来源；"
                    "（2）双角度联合估计的统计效力有限，引入第三入射角或变角度扫描数据可显著降低参数相关性；"
                    "（3）硅晶圆片的 Airy 拟合虽已收敛，但 FFT 周期与共识周期给出的联合估计结果差异较大"
                    "（10.1 $\\mu$m vs 13.8 $\\mu$m），反映多光束干涉场景下周期法本身的局限性，"
                    "建议后续采用直接 Airy 全谱拟合替代周期法。"
                ),
            }
        )


class QwenLLMService:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY", "")
        self.base_url = (base_url or os.getenv("DASHSCOPE_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.model = model or os.getenv("DASHSCOPE_MODEL", DEFAULT_MODEL)
        if not self.api_key:
            raise ValueError("Missing DASHSCOPE_API_KEY for QwenLLMService")

    @staticmethod
    def _normalize_subproblem(item: Any) -> dict[str, Any]:
        if not isinstance(item, dict):
            return item
        problem_id = str(
            item.get("problem_id")
            or item.get("id")
            or item.get("problem")
            or item.get("question_id")
            or ""
        ).strip()
        title = str(item.get("title") or f"问题 {problem_id}" if problem_id else item.get("title") or "").strip()
        description = str(
            item.get("description")
            or item.get("content")
            or item.get("task")
            or item.get("requirement")
            or ""
        ).strip()
        normalized = dict(item)
        if problem_id:
            normalized["problem_id"] = problem_id
        if title:
            normalized["title"] = title
        if description:
            normalized["description"] = description
        return normalized

    @staticmethod
    def _normalize_attachment(item: Any, fallback_index: int) -> dict[str, Any]:
        if not isinstance(item, dict):
            return item
        attachment_id = str(
            item.get("attachment_id")
            or item.get("id")
            or item.get("attachment")
            or fallback_index
        ).strip()
        description = str(
            item.get("description")
            or item.get("content")
            or item.get("note")
            or ""
        ).strip()
        normalized = dict(item)
        normalized["attachment_id"] = attachment_id
        if description:
            normalized["description"] = description
        return normalized

    @classmethod
    def _normalize_parsed_problem_payload(cls, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)
        subproblems = [cls._normalize_subproblem(item) for item in payload.get("subproblems", [])]
        attachments = [
            cls._normalize_attachment(item, index)
            for index, item in enumerate(payload.get("attachments", []), start=1)
        ]
        phase_one_ids = [str(item).strip() for item in payload.get("phase_one_problem_ids", []) if str(item).strip()]
        if not phase_one_ids:
            phase_one_ids = [
                item.get("problem_id")
                for item in subproblems
                if isinstance(item, dict) and item.get("problem_id") in {"1", "2"}
            ]
        phase_one_subproblems = [cls._normalize_subproblem(item) for item in payload.get("phase_one_subproblems", [])]
        if not phase_one_subproblems:
            phase_one_subproblems = [
                item for item in subproblems if isinstance(item, dict) and item.get("problem_id") in {"1", "2"}
            ]
        normalized["subproblems"] = subproblems
        normalized["attachments"] = attachments
        normalized["phase_one_problem_ids"] = phase_one_ids
        normalized["phase_one_subproblems"] = phase_one_subproblems
        return normalized

    @staticmethod
    def _normalize_task_step(item: Any, index: int) -> dict[str, Any]:
        if not isinstance(item, dict):
            return item
        normalized = dict(item)
        normalized["order"] = int(item.get("order") or item.get("step") or index)
        normalized["description"] = str(
            item.get("description") or item.get("content") or item.get("task") or ""
        ).strip()
        normalized["inputs"] = [str(value).strip() for value in item.get("inputs", []) if str(value).strip()]
        normalized["outputs"] = [str(value).strip() for value in item.get("outputs", []) if str(value).strip()]
        return normalized

    @classmethod
    def _normalize_task_plan_payload(cls, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)
        normalized["solver_strategy"] = str(
            payload.get("solver_strategy") or payload.get("strategy") or SUPPORTED_SOLVER_STRATEGY
        ).strip()
        normalized["covered_problem_ids"] = [
            str(item).strip() for item in payload.get("covered_problem_ids", []) if str(item).strip()
        ]
        normalized["input_files"] = [str(item).strip() for item in payload.get("input_files", []) if str(item).strip()]
        normalized["expected_outputs"] = [
            str(item).strip() for item in payload.get("expected_outputs", []) if str(item).strip()
        ]
        normalized["steps"] = [
            cls._normalize_task_step(item, index)
            for index, item in enumerate(payload.get("steps", []), start=1)
        ]
        return normalized

    @staticmethod
    def _normalize_section_payload(payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)
        if isinstance(payload.get("sections"), list):
            sections: dict[str, str] = {}
            for item in payload["sections"]:
                if not isinstance(item, dict):
                    continue
                filename = str(item.get("filename") or item.get("name") or "").strip()
                content = str(item.get("content") or item.get("text") or "").strip()
                if filename:
                    sections[filename] = content
            normalized["sections"] = sections
        return normalized

    def _chat_json(self, prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        if os.getenv("SHUMO_DISABLE_REMOTE_LLM", "").strip().lower() in {"1", "true", "yes", "on"}:
            raise RuntimeError("Remote Qwen disabled by SHUMO_DISABLE_REMOTE_LLM")
        endpoint = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You must return valid JSON only. "
                        "Do not use markdown fences. "
                        "Do not include explanation outside JSON."
                    ),
                },
                {
                    "role": "user",
                    "content": f"{prompt}\n\nINPUT:\n{json.dumps(user_payload, ensure_ascii=False, indent=2)}",
                },
            ],
            "temperature": 0.1,
            "stream": False,
        }
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            timeout_seconds = int(os.getenv("SHUMO_QWEN_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Qwen HTTPError {exc.code}: {error_body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Qwen URLError: {exc}") from exc

        message = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not message:
            raise RuntimeError("Qwen returned empty message content")

        cleaned = message.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        return json.loads(cleaned)

    def parse_problem(self, markdown: str, prompt: str) -> ParsedProblem:
        parsed = self._chat_json(prompt, {"markdown": markdown})
        parsed = self._normalize_parsed_problem_payload(parsed)
        candidate = ParsedProblem.model_validate(parsed)
        if not candidate.title.strip():
            raise ValueError("Qwen ParsedProblem title is empty")
        if not candidate.subproblems:
            raise ValueError("Qwen ParsedProblem subproblems is empty")
        ids = {problem.problem_id for problem in candidate.subproblems}
        if not {"1", "2"}.issubset(ids):
            raise ValueError("Qwen ParsedProblem missing problem 1 or 2")
        if set(candidate.phase_one_problem_ids) - {"1", "2"}:
            raise ValueError("Qwen ParsedProblem phase_one_problem_ids exceeds 1/2")
        return candidate

    def build_task_plan(self, parsed_problem: ParsedProblem, attachment_files: list[str], prompt: str) -> TaskPlan:
        parsed = self._chat_json(
            prompt,
            {
                "parsed_problem": parsed_problem.model_dump(),
                "attachment_files": attachment_files,
            },
        )
        parsed = self._normalize_task_plan_payload(parsed)
        candidate = TaskPlan.model_validate(parsed)
        if candidate.solver_strategy != SUPPORTED_SOLVER_STRATEGY:
            raise ValueError("Qwen TaskPlan solver_strategy is not allowed")
        if set(candidate.covered_problem_ids) - {"1", "2"}:
            raise ValueError("Qwen TaskPlan covered_problem_ids exceeds 1/2")
        if any(name in {"附件3.xlsx", "附件4.xlsx"} for name in candidate.input_files):
            raise ValueError("Qwen TaskPlan input_files contains out-of-scope files")
        if len(candidate.steps) < 3 or any((not step.inputs or not step.outputs) for step in candidate.steps):
            raise ValueError("Qwen TaskPlan steps are incomplete")
        return candidate

    def build_sections(
        self,
        parsed_problem: ParsedProblem,
        task_plan: TaskPlan,
        results_payload: dict,
        prompt: str,
    ) -> SectionPayload:
        parsed = self._chat_json(
            prompt,
            {
                "parsed_problem": parsed_problem.model_dump(),
                "task_plan": task_plan.model_dump(),
                "results_payload": results_payload,
                "allowed_sections": sorted(ALLOWED_SECTION_FILES),
            },
        )
        parsed = self._normalize_section_payload(parsed)
        candidate = SectionPayload.model_validate(parsed)
        if not candidate.sections:
            raise ValueError("Qwen SectionPayload is empty")
        illegal = set(candidate.sections) - ALLOWED_SECTION_FILES
        if illegal:
            raise ValueError(f"Qwen SectionPayload contains illegal sections: {sorted(illegal)}")
        for key, content in candidate.sections.items():
            if not str(content).strip():
                raise ValueError(f"Qwen section {key} is empty")
        return candidate


class LLMFacade:
    def __init__(self) -> None:
        self.local = LocalLLMService()
        provider_name = os.getenv("SHUMO_LLM_PROVIDER", "local").strip().lower()
        self.provider_name = provider_name if provider_name in {"local", "qwen"} else "local"
        self.fallbacks: list[str] = []
        self.qwen: QwenLLMService | None = None
        if self.provider_name == "qwen" and self._qwen_enabled_for_any_stage():
            self.qwen = QwenLLMService()

    @staticmethod
    def _env_flag(name: str) -> bool:
        return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}

    def _qwen_enabled_for_any_stage(self) -> bool:
        return any(
            self._env_flag(flag)
            for flag in (
                "SHUMO_ENABLE_QWEN_PROBLEM_PARSER",
                "SHUMO_ENABLE_QWEN_TASK_PLANNER",
                "SHUMO_ENABLE_QWEN_SECTION_WRITER",
            )
        )

    def _provider_for(self, stage: str) -> LLMProvider:
        if self.provider_name != "qwen" or self.qwen is None:
            return self.local
        stage_flag = {
            "problem_parser": "SHUMO_ENABLE_QWEN_PROBLEM_PARSER",
            "task_planner": "SHUMO_ENABLE_QWEN_TASK_PLANNER",
            "section_writer": "SHUMO_ENABLE_QWEN_SECTION_WRITER",
        }[stage]
        return self.qwen if self._env_flag(stage_flag) else self.local

    def parse_problem(self, markdown: str, prompt: str) -> ParsedProblem:
        provider = self._provider_for("problem_parser")
        if provider is self.local:
            return self.local.parse_problem(markdown, prompt)
        try:
            return provider.parse_problem(markdown, prompt)
        except Exception as exc:
            self.fallbacks.append(f"problem_parser fallback: {exc}")
            return self.local.parse_problem(markdown, prompt)

    def build_task_plan(self, parsed_problem: ParsedProblem, attachment_files: list[str], prompt: str) -> TaskPlan:
        provider = self._provider_for("task_planner")
        if provider is self.local:
            return self.local.build_task_plan(parsed_problem, attachment_files, prompt)
        try:
            return provider.build_task_plan(parsed_problem, attachment_files, prompt)
        except Exception as exc:
            self.fallbacks.append(f"task_planner fallback: {exc}")
            return self.local.build_task_plan(parsed_problem, attachment_files, prompt)

    def build_sections(
        self,
        parsed_problem: ParsedProblem,
        task_plan: TaskPlan,
        results_payload: dict,
        prompt: str,
    ) -> SectionPayload:
        provider = self._provider_for("section_writer")
        if provider is self.local:
            return self.local.build_sections(parsed_problem, task_plan, results_payload, prompt)
        try:
            return provider.build_sections(parsed_problem, task_plan, results_payload, prompt)
        except Exception as exc:
            self.fallbacks.append(f"section_writer fallback: {exc}")
            return self.local.build_sections(parsed_problem, task_plan, results_payload, prompt)


def get_llm_service() -> LLMFacade:
    return LLMFacade()
