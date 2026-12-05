import pytest

from agent_steer_demo.litellm_model import LiteLLMModel
from agent_steer_demo.loop import LoopSettings
from agent_steer_demo.server import make_app
from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools


def test_make_app_uses_the_model_from_env_and_the_demo_repo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODEL", "zai/glm-5.1")

    registry = make_app().state.registry

    assert isinstance(registry.model, LiteLLMModel)
    assert (registry.model.model, registry.model.max_output_tokens) == (
        "zai/glm-5.1",
        2000,
    )
    assert registry.tools == FileTools.from_directory(DEMO_REPO_DIR)
    assert registry.settings == LoopSettings()


def test_make_app_defaults_to_gpt_5_mini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MODEL", raising=False)

    assert make_app().state.registry.model.model == "openai/gpt-5-mini"
