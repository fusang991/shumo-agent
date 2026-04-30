import os

from shumo_agent.services.llm_service import LLMFacade


def test_local_provider_is_default(monkeypatch):
    monkeypatch.delenv("SHUMO_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_PROBLEM_PARSER", raising=False)
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_TASK_PLANNER", raising=False)
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_SECTION_WRITER", raising=False)
    facade = LLMFacade()
    assert facade.provider_name == "local"
    assert facade.qwen is None


def test_qwen_provider_requires_stage_enable_and_key(monkeypatch):
    monkeypatch.setenv("SHUMO_LLM_PROVIDER", "qwen")
    monkeypatch.setenv("SHUMO_ENABLE_QWEN_PROBLEM_PARSER", "1")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    facade = LLMFacade()
    assert facade.provider_name == "qwen"
    assert facade.qwen is not None


def test_qwen_provider_not_constructed_when_all_stages_disabled(monkeypatch):
    monkeypatch.setenv("SHUMO_LLM_PROVIDER", "qwen")
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_PROBLEM_PARSER", raising=False)
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_TASK_PLANNER", raising=False)
    monkeypatch.delenv("SHUMO_ENABLE_QWEN_SECTION_WRITER", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    facade = LLMFacade()
    assert facade.provider_name == "qwen"
    assert facade.qwen is None
