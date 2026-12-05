"""The loop's Model over LiteLLM's Responses API, for any provider LiteLLM supports.

The loop keeps its input in the Responses API format (function_call,
function_call_output, user messages, reasoning items); LiteLLM translates it for
providers without that API. Verified with real runs on OpenAI and Z.ai.
"""

import os
from collections.abc import Awaitable, Callable
from typing import Any

# Read the bundled price table instead of downloading it on import.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import litellm
from litellm.types.llms.openai import ResponsesAPIResponse
from pydantic import BaseModel

from agent_steer_demo.loop import Item, ModelReply, ToolCall
from agent_steer_demo.tools import TOOL_SCHEMAS

litellm.suppress_debug_info = True

INSTRUCTIONS = (
    "You investigate a code repository with the list_files and read_file tools. "
    "Answer in two or three sentences, naming the file and the value you found."
)

type Create = Callable[..., Awaitable[Any]]


class LiteLLMModel:
    def __init__(
        self, model: str, max_output_tokens: int, create: Create = litellm.aresponses
    ) -> None:
        self.model = model  # provider/model, e.g. openai/gpt-5-mini or zai/glm-5.1
        self.max_output_tokens = max_output_tokens
        self.create = create

    async def respond(self, items: list[Item]) -> ModelReply:
        response = await self.create(
            model=self.model,
            instructions=INSTRUCTIONS,
            input=items,
            tools=TOOL_SCHEMAS,
            parallel_tool_calls=False,
            max_output_tokens=self.max_output_tokens,
            drop_params=True,  # Z.ai rejects parallel_tool_calls; see to_reply
        )
        return to_reply(response)


def to_reply(response: ResponsesAPIResponse) -> ModelReply:
    """Every output item goes back as a dict, reasoning included; at most one call.

    A provider without parallel_tool_calls may return several calls in one reply.
    Only the first is kept, so every call left in the history gets a result.
    """
    if response.status != "completed":
        details = response.incomplete_details
        reason = details.reason if details is not None else response.status
        raise RuntimeError(f"model response {response.status}: {reason}")
    output = [_as_dict(item) for item in response.output]
    calls = [item for item in output if item.get("type") == "function_call"]
    if not calls:
        return ModelReply(output, None, _output_text(output))
    first = calls[0]
    kept = [item for item in output if item not in calls or item is first]
    call = ToolCall(str(first["call_id"]), str(first["name"]), str(first["arguments"]))
    return ModelReply(kept, call)


def _as_dict(item: BaseModel | dict[str, Any]) -> Item:
    if isinstance(item, BaseModel):
        return item.model_dump(exclude_none=True)
    return {key: value for key, value in item.items() if value is not None}


def _output_text(output: list[Item]) -> str:
    parts = [
        part
        for item in output
        if item.get("type") == "message"
        for part in _content(item)
    ]
    return "".join(
        str(part.get("text", "")) for part in parts if part.get("type") == "output_text"
    )


def _content(item: Item) -> list[dict[str, object]]:
    content = item.get("content")
    if not isinstance(content, list):
        return []
    return [part for part in content if isinstance(part, dict)]
