import pytest

from agent_steer_demo.loop import LoopSettings
from agent_steer_demo.openai_model import OpenAIModel
from agent_steer_demo.server import openai_app
from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools


def test_openai_app_uses_the_model_from_env_and_the_demo_repo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")

    registry = openai_app().state.registry

    assert isinstance(registry.model, OpenAIModel)
    assert (registry.model.model, registry.model.max_output_tokens) == (
        "test-model",
        2000,
    )
    assert registry.tools == FileTools.from_directory(DEMO_REPO_DIR)
    assert registry.settings == LoopSettings()


def test_openai_app_defaults_to_gpt_5_mini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    assert openai_app().state.registry.model.model == "gpt-5-mini"
