from shumo_agent.models import ParsedProblem, SubProblem
from shumo_agent.nodes.section_writer import _sanitize_section_content
from shumo_agent.services.llm_service import LLMFacade, QwenLLMService


def test_problem_parser_falls_back_to_local(monkeypatch):
    monkeypatch.setenv("SHUMO_LLM_PROVIDER", "qwen")
    monkeypatch.setenv("SHUMO_ENABLE_QWEN_PROBLEM_PARSER", "1")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    facade = LLMFacade()

    class BrokenQwen:
        def parse_problem(self, markdown, prompt):
            raise RuntimeError("boom")

    facade.qwen = BrokenQwen()
    parsed = facade.parse_problem("# B题\n\n问题 1 aaa\n\n问题 2 bbb", "prompt")
    assert parsed.title == "B题"
    assert any("problem_parser fallback" in item for item in facade.fallbacks)


def test_task_planner_falls_back_to_local(monkeypatch):
    monkeypatch.setenv("SHUMO_LLM_PROVIDER", "qwen")
    monkeypatch.setenv("SHUMO_ENABLE_QWEN_TASK_PLANNER", "1")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    facade = LLMFacade()

    class BrokenQwen:
        def build_task_plan(self, parsed_problem, attachment_files, prompt):
            raise RuntimeError("boom")

    facade.qwen = BrokenQwen()
    parsed_problem = ParsedProblem(
        title="B题",
        background="背景",
        subproblems=[
            SubProblem(problem_id="1", title="问题 1", description="a"),
            SubProblem(problem_id="2", title="问题 2", description="b"),
        ],
        phase_one_problem_ids=["1", "2"],
        phase_one_subproblems=[
            SubProblem(problem_id="1", title="问题 1", description="a"),
            SubProblem(problem_id="2", title="问题 2", description="b"),
        ],
    )
    plan = facade.build_task_plan(parsed_problem, ["附件1.xlsx", "附件2.xlsx"], "prompt")
    assert plan.solver_strategy == "baseline_sic_joint_n_d_hybrid_period"
    assert any("task_planner fallback" in item for item in facade.fallbacks)


def test_qwen_normalizes_problem_parser_alias_fields(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    service = QwenLLMService()

    service._chat_json = lambda prompt, payload: {
        "title": "B题",
        "background": "背景",
        "subproblems": [
            {"id": "1", "description": "问题1描述"},
            {"id": "2", "description": "问题2描述"},
        ],
        "attachments": [
            {"id": "1", "description": "附件1说明"},
            {"id": "2", "description": "附件2说明"},
        ],
        "output_requirements": ["输出结果"],
    }

    parsed = service.parse_problem("# B题", "prompt")
    assert parsed.subproblems[0].problem_id == "1"
    assert parsed.subproblems[0].title == "问题 1"
    assert parsed.attachments[0].attachment_id == "1"
    assert parsed.phase_one_problem_ids == ["1", "2"]


def test_qwen_normalizes_task_plan_alias_fields(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    service = QwenLLMService()
    parsed_problem = ParsedProblem(
        title="B题",
        background="背景",
        subproblems=[
            SubProblem(problem_id="1", title="问题 1", description="a"),
            SubProblem(problem_id="2", title="问题 2", description="b"),
        ],
        phase_one_problem_ids=["1", "2"],
        phase_one_subproblems=[
            SubProblem(problem_id="1", title="问题 1", description="a"),
            SubProblem(problem_id="2", title="问题 2", description="b"),
        ],
    )

    service._chat_json = lambda prompt, payload: {
        "objective": "完成前两问",
        "strategy": "baseline_sic_joint_n_d_hybrid_period",
        "covered_problem_ids": ["1", "2"],
        "method_by_problem": {"1": "方法1", "2": "方法2"},
        "input_files": ["附件1.xlsx", "附件2.xlsx"],
        "steps": [
            {"step": 1, "task": "步骤1", "inputs": ["a"], "outputs": ["b"]},
            {"step": 2, "task": "步骤2", "inputs": ["b"], "outputs": ["c"]},
            {"step": 3, "task": "步骤3", "inputs": ["c"], "outputs": ["d"]},
        ],
        "expected_outputs": ["results.json"],
    }

    plan = service.build_task_plan(parsed_problem, ["附件1.xlsx", "附件2.xlsx"], "prompt")
    assert plan.solver_strategy == "baseline_sic_joint_n_d_hybrid_period"
    assert plan.steps[0].order == 1
    assert plan.steps[0].description == "步骤1"


def test_sanitize_section_content_trims_and_escapes_keywords():
    raw = "```tex\n碳化硅_外延层 & LangGraph\n```"
    cleaned = _sanitize_section_content("keywords.tex", raw)
    assert "```" not in cleaned
    assert "\\_" in cleaned
    assert "\\&" in cleaned


def test_sanitize_section_content_preserves_keyword_quad_separator():
    raw = "碳化硅_外延层\\quad 红外&干涉"
    cleaned = _sanitize_section_content("keywords.tex", raw)
    assert "；" in cleaned
    assert "\\quad" not in cleaned
    assert "\\textbackslash{}quad" not in cleaned
    assert "碳化硅\\_外延层" in cleaned
    assert "红外\\&干涉" in cleaned
