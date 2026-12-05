import asyncio
from typing import Any

import pytest
from litellm.types.llms.openai import ResponsesAPIResponse
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
    ResponseReasoningItem,
)
from openai.types.responses.response import IncompleteDetails

from agent_steer_demo.litellm_model import INSTRUCTIONS, LiteLLMModel, to_reply
from agent_steer_demo.loop import ToolCall
from agent_steer_demo.tools import TOOL_SCHEMAS

REASONING = ResponseReasoningItem(id="rs_1", type="reasoning", summary=[])
CALL = ResponseFunctionToolCall(
    type="function_call", call_id="c1", name="read_file", arguments='{"path": "a.py"}'
)
SECOND_CALL = ResponseFunctionToolCall(
    type="function_call", call_id="c2", name="list_files", arguments='{"dir": ""}'
)
MESSAGE = ResponseOutputMessage(
    id="msg_1",
    type="message",
    role="assistant",
    status="completed",
    content=[ResponseOutputText(type="output_text", text="done", annotations=[])],
)


def response(
    *output: Any, status: str = "completed", details: IncompleteDetails | None = None
) -> ResponsesAPIResponse:
    return ResponsesAPIResponse.model_construct(
        status=status, output=list(output), incomplete_details=details
    )


def test_to_reply_returns_call_and_keeps_reasoning_item() -> None:
    reply = to_reply(response(REASONING, CALL))

    assert reply.call == ToolCall("c1", "read_file", '{"path": "a.py"}')
    assert [item["type"] for item in reply.output] == ["reasoning", "function_call"]


def test_to_reply_keeps_only_first_call_when_provider_returns_several() -> None:
    reply = to_reply(response(REASONING, CALL, SECOND_CALL))

    assert reply.call == ToolCall("c1", "read_file", '{"path": "a.py"}')
    assert [item.get("call_id") for item in reply.output] == [None, "c1"]


def test_to_reply_reads_dict_items_and_drops_none_values() -> None:
    item = {
        "type": "function_call",
        "call_id": "c1",
        "name": "read_file",
        "arguments": '{"path": "a.py"}',
        "status": None,
    }

    reply = to_reply(response(item))

    assert reply.output == [{k: v for k, v in item.items() if v is not None}]
    assert reply.call == ToolCall("c1", "read_file", '{"path": "a.py"}')


def test_to_reply_returns_text_when_there_is_no_call() -> None:
    reply = to_reply(response(REASONING, MESSAGE))

    assert (reply.call, reply.text) == (None, "done")


def test_to_reply_returns_empty_text_when_message_has_no_content() -> None:
    message = {"type": "message", "role": "assistant", "content": None}

    reply = to_reply(response(message))

    assert (reply.call, reply.text) == (None, "")


def test_to_reply_raises_when_response_is_incomplete() -> None:
    with pytest.raises(
        RuntimeError, match="model response incomplete: max_output_tokens"
    ):
        to_reply(
            response(
                REASONING,
                status="incomplete",
                details=IncompleteDetails(reason="max_output_tokens"),
            )
        )


def test_to_reply_raises_with_status_when_there_are_no_details() -> None:
    with pytest.raises(RuntimeError, match="model response failed: failed"):
        to_reply(response(status="failed"))


def test_respond_sends_tools_one_call_at_a_time_and_the_token_cap() -> None:
    sent: dict[str, Any] = {}

    async def create(**kwargs: Any) -> ResponsesAPIResponse:
        sent.update(kwargs)
        return response(MESSAGE)

    model = LiteLLMModel("zai/glm-5.1", max_output_tokens=2000, create=create)
    items: list[dict[str, object]] = [{"role": "user", "content": "find the timeout"}]

    reply = asyncio.run(model.respond(items))

    assert reply.text == "done"
    assert sent == {
        "model": "zai/glm-5.1",
        "instructions": INSTRUCTIONS,
        "input": items,
        "tools": TOOL_SCHEMAS,
        "parallel_tool_calls": False,
        "max_output_tokens": 2000,
        "drop_params": True,
    }
