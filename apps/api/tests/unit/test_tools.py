from pathlib import Path

import pytest

from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools

TOOLS = FileTools(
    {
        "README.md": "# app\n",
        "legacy/http_client.py": "TIMEOUT = 5\n",
        "legacy/jobs.py": "jobs\n",
        "services/http.py": "DEFAULT_TIMEOUT = 10\n",
    }
)


@pytest.mark.parametrize("directory", ["", ".", "/", "./", " "])
def test_list_files_lists_root_when_dir_is_a_root_variant(directory: str) -> None:
    assert TOOLS.list_files(directory) == "README.md\nlegacy/\nservices/"


@pytest.mark.parametrize("directory", ["legacy", "legacy/", "./legacy", "/legacy"])
def test_list_files_accepts_slash_variants_of_dir(directory: str) -> None:
    assert TOOLS.list_files(directory) == "http_client.py\njobs.py"


@pytest.mark.parametrize("directory", ["leg", "README.md", "missing", "../legacy"])
def test_list_files_returns_error_when_dir_does_not_exist(directory: str) -> None:
    assert TOOLS.list_files(directory) == f"error: no such directory: {directory}"


@pytest.mark.parametrize(
    "path", ["services/http.py", "./services/http.py", "/services/http.py"]
)
def test_read_file_returns_content_when_path_exists(path: str) -> None:
    assert TOOLS.read_file(path) == "DEFAULT_TIMEOUT = 10\n"


@pytest.mark.parametrize(
    "path", ["legacy", "services/missing.py", "../../etc/passwd", ""]
)
def test_read_file_returns_error_when_path_is_not_a_file(path: str) -> None:
    assert TOOLS.read_file(path) == f"error: no such file: {path}"


@pytest.mark.parametrize(
    ("name", "arguments", "expected"),
    [
        ("list_files", '{"dir": "legacy"}', "http_client.py\njobs.py"),
        ("read_file", '{"path": "legacy/http_client.py"}', "TIMEOUT = 5\n"),
        ("delete_file", "{}", "error: unknown tool: delete_file"),
        ("read_file", "{not json", "error: arguments are not valid JSON"),
        ("read_file", '["legacy"]', "error: arguments must be a JSON object"),
        ("read_file", "{}", "error: missing string argument: path"),
        ("read_file", '{"path": 1}', "error: missing string argument: path"),
    ],
)
def test_execute_tool_dispatches_by_name_and_reports_bad_arguments(
    name: str, arguments: str, expected: str
) -> None:
    assert TOOLS.execute_tool(name, arguments) == expected


def test_from_directory_keys_files_by_relative_posix_path(tmp_path: Path) -> None:
    (tmp_path / "legacy").mkdir()
    (tmp_path / "legacy" / "http_client.py").write_text(
        "TIMEOUT = 5\n", encoding="utf-8"
    )
    (tmp_path / "README.md").write_text("# app\n", encoding="utf-8")

    assert FileTools.from_directory(tmp_path).files == {
        "README.md": "# app\n",
        "legacy/http_client.py": "TIMEOUT = 5\n",
    }


def test_demo_repo_has_a_timeout_in_legacy_and_in_services() -> None:
    repo = FileTools.from_directory(DEMO_REPO_DIR)
    assert "TIMEOUT = 5" in repo.read_file("legacy/http_client.py")
    assert "DEFAULT_TIMEOUT = 10" in repo.read_file("services/http.py")
