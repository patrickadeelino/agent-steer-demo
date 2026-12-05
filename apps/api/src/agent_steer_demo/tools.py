"""The agent's tools over a fake repository kept in memory.

The files are read from disk once, when the repository is loaded; the tools only
look up that in-memory copy.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

DEMO_REPO_DIR = Path(__file__).resolve().parents[2] / "demo_repo"


@dataclass(frozen=True, slots=True)
class FileTools:
    """The agent's tools (list_files, read_file) over files loaded in memory."""

    files: Mapping[str, str]

    @classmethod
    def from_directory(cls, root: Path) -> FileTools:
        """Load every file under `root` into memory, keyed by its relative path."""
        return cls(
            {
                path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
                for path in sorted(root.rglob("*"))
                if path.is_file()
            }
        )

    def list_files(self, directory: str) -> str:
        """Files and folders directly inside `directory`; folders end with '/'."""
        prefix = _normalize(directory)
        if prefix:
            prefix += "/"
        entries = {
            _first_segment(path.removeprefix(prefix))
            for path in self.files
            if path.startswith(prefix)
        }
        if not entries:
            return f"error: no such directory: {directory}"
        return "\n".join(sorted(entries))

    def read_file(self, path: str) -> str:
        content = self.files.get(_normalize(path))
        if content is None:
            return f"error: no such file: {path}"
        return content

    def execute_tool(self, name: str, arguments: str) -> str:
        """Run a tool call as the model sent it: a name and a JSON string."""
        try:
            parsed = json.loads(arguments)
        except json.JSONDecodeError:
            return "error: arguments are not valid JSON"
        if not isinstance(parsed, dict):
            return "error: arguments must be a JSON object"
        if name == "list_files":
            return _call(self.list_files, parsed, "dir")
        if name == "read_file":
            return _call(self.read_file, parsed, "path")
        return f"error: unknown tool: {name}"


def _call(tool: Callable[[str], str], arguments: dict[str, object], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str):
        return f"error: missing string argument: {key}"
    return tool(value)


def _normalize(path: str) -> str:
    cleaned = path.strip().removeprefix("./").strip("/")
    if cleaned == ".":
        return ""
    return cleaned


def _first_segment(rest: str) -> str:
    head, slash, _ = rest.partition("/")
    return head + slash


TOOL_SCHEMAS: list[dict[str, object]] = [
    {
        "type": "function",
        "name": "list_files",
        "description": (
            "List the files and folders directly inside a folder of the repository. "
            'Use "" for the root.'
        ),
        "parameters": {
            "type": "object",
            "properties": {"dir": {"type": "string"}},
            "required": ["dir"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "read_file",
        "description": "Read a file of the repository.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]
