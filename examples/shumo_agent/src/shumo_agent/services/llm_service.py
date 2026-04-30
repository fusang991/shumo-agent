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
        replacements = {
            "\\": r"\textbackslash{}",
            "_": r"\_",
            "%": r"\%",
            "&": r"\&",
            "#": r"\#",
            "{": r"\{",
            "}": r"\}",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text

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
        reliability_payload = results_payload.get("reliability", {})
        failure_criteria = reliability_payload.get("failure_criteria", {})
        method_comparison_summary = reliability_payload.get("method_comparison", {}).get("summary", {})
        sensitivity_summary = reliability_payload.get("sensitivity", {}).get("summary", {})
        prior_ablation_summary = reliability_payload.get("sensitivity", {}).get("prior_ablation", {}).get("summary", {})
        residual_summary = reliability_payload.get("residuals", {})
        thickness_summary = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("estimated_thickness_um", "待计算")
        )
        refractive_index = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("estimated_refractive_index", "待计算")
        )
        reliability_summary = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("reliability_note", "待分析")
        )
        reliability_level = LocalLLMService._latex_escape(
            failure_criteria.get("overall_reliability_level", "待评估")
        )
        comparison_note = LocalLLMService._latex_escape(
            method_comparison_summary.get("comparison_note", "方法对比待补充。")
        )
        official_method = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("official_method", method_comparison_summary.get("official_method", "待确定"))
        )
        recommended_method = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("recommended_method", method_comparison_summary.get("recommended_method", "待确定"))
        )
        selection_reason = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("selection_reason", method_comparison_summary.get("selection_reason", "采用理由待补充。"))
        )
        evaluated_full_spectrum_rmse = LocalLLMService._latex_escape(
            residual_summary.get("full_spectrum_summary", {}).get("mean_evaluated_normalized_rmse", "待评估")
        )
        screening_note = LocalLLMService._latex_escape(
            residual_summary.get("full_spectrum_summary", {}).get("screening_note", "正式评价波段待补充。")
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
        solver_strategy = LocalLLMService._latex_escape(
            results_payload.get("summary", {}).get("solver_strategy", task_plan.solver_strategy)
        )
        phase_one_desc = LocalLLMService._latex_escape(
            "；".join(problem.description for problem in parsed_problem.phase_one_subproblems)
        )
        steps_summary = "\n".join(
            f"{step.order}. {LocalLLMService._latex_escape(step.description)}" for step in task_plan.steps
        )
        return SectionPayload(
            sections={
                "abstract.tex": (
                    "本文针对碳化硅外延层厚度确定问题，围绕前两问构建正向求解流程。"
                    f"当前系统采用 {solver_strategy} 联合估计求解器完成题面解析、任务规划、数据求解、结果整理与论文生成。"
                    f"当前结果给出的厚度估计为 {thickness_summary} um，有效折射率估计为 {refractive_index}，"
                    f"总体可靠性等级为 {reliability_level}。正式主方法为 {official_method}，当前最终采用的方法为 {recommended_method}。"
                    f"采用理由为：{selection_reason} "
                    f"正式评价全谱残差的平均归一化 RMSE 为 {evaluated_full_spectrum_rmse}。"
                    f"正式评价波段说明：{screening_note}。 "
                    f"prior 敏感性结论为：{prior_sensitivity_note} "
                    f"当前可靠性结论为：{reliability_summary}"
                ),
                "keywords.tex": "碳化硅外延层\\quad 红外干涉\\quad 厚度测量\\quad LangGraph",
                "problem_restatement.tex": (
                    f"本题题目为《{parsed_problem.title}》。第一阶段仅处理问题 1 和问题 2，其核心要求包括：{phase_one_desc}"
                ),
                "problem_analysis.tex": (
                    "题目包含数学模型建立、算法设计以及对实测数据的结果解释。"
                    "第一阶段采用顺序工作流，将题面理解、方法决策、数值求解、结果整理和论文写作解耦。"
                ),
                "assumptions.tex": (
                    "\\begin{enumerate}\n"
                    "\\item 第一阶段只处理题面中的问题 1 和问题 2。\n"
                    "\\item 第一阶段将碳化硅折射率简化为待估的有效常数，以控制求解复杂度并保持物理可解释性。\n"
                    "\\item 论文中的结果说明以 results.json 中的字段为准。\n"
                    "\\end{enumerate}"
                ),
                "symbols.tex": (
                    "\\begin{center}\n"
                    "\\begin{tabular}{cc}\n"
                    "\\hline\n"
                    "符号 & 含义 \\\\ \\hline\n"
                    "$d$ & 外延层厚度 \\\\ \\hline\n"
                    "$\\lambda$ & 光波波长 \\\\ \\hline\n"
                    "$n$ & 折射率 \\\\ \\hline\n"
                    "\\end{tabular}\n"
                    "\\end{center}"
                ),
                "modeling.tex": (
                    "按照任务规划，第一阶段的执行步骤如下：\n\n"
                    f"{steps_summary}\n\n"
                    f"当前被选中的 solver 策略为 {solver_strategy}。其中问题 1 使用单次反射透射干涉模型，"
                    "问题 2 使用附件 1 与附件 2 的光谱数据，在物理边界约束下联合估计厚度与有效折射率，并完成可靠性说明。"
                ),
                "results.tex": (
                    f"当前 results.json 中记录的厚度联合估计结果为 {thickness_summary} um，对应的有效折射率估计为 {refractive_index}。"
                    f"总体可靠性等级为 {reliability_level}。"
                    f"正式主方法为 {official_method}，当前最终采用的方法为 {recommended_method}。"
                    f"采用理由：{selection_reason} "
                    f"方法裁决摘要：{comparison_note} "
                    f"参数扰动敏感性结论：{sensitivity_note} "
                    f"正式评价全谱残差的平均归一化 RMSE 为 {evaluated_full_spectrum_rmse}。"
                    f"正式评价波段说明：{screening_note}。 "
                    f"prior 敏感性等级为 {prior_dependence_level}，结论为：{prior_sensitivity_note} "
                    f"综合可靠性摘要为：{reliability_summary} "
                    "该结果已由真实联合估计求解器生成，并直接驱动论文章节写作。"
                ),
                "conclusion.tex": (
                    "第一阶段已完成 LangGraph 正向骨架与真实联合估计求解器的联通，并验证了从题面到论文编译的主链可运行。"
                    f"当前正式主方法为 {official_method}，最终采用的方法为 {recommended_method}，采用理由为：{selection_reason} "
                    f"当前正式评价全谱残差已切换到整段点位拟合，正式评价波段说明为：{screening_note}。 "
                    f"prior 敏感性结论为：{prior_sensitivity_note}"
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
