import asyncio
from typing import Any, cast

import pytest
from openai import AsyncOpenAI
from openai.types.responses import (
    Response,
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
    ResponseReasoningItem,
)
from openai.types.responses.response import IncompleteDetails

from agent_steer_demo.loop import ToolCall
from agent_steer_demo.openai_model import INSTRUCTIONS, OpenAIModel, to_reply
from agent_steer_demo.tools import TOOL_SCHEMAS

REASONING = ResponseReasoningItem(id="rs_1", type="reasoning", summary=[])
CALL = ResponseFunctionToolCall(
    type="function_call", call_id="c1", name="read_file", arguments='{"path": "a.py"}'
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
) -> Response:
    return Response.model_construct(
        status=status, output=list(output), incomplete_details=details
    )


def test_to_reply_returns_call_and_keeps_reasoning_item() -> None:
    reply = to_reply(response(REASONING, CALL))

    assert reply.call == ToolCall("c1", "read_file", '{"path": "a.py"}')
    assert [item["type"] for item in reply.output] == ["reasoning", "function_call"]


def test_to_reply_returns_text_when_there_is_no_call() -> None:
    reply = to_reply(response(REASONING, MESSAGE))

    assert (reply.call, reply.text) == (None, "done")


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


class FakeResponses:
    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> Response:
        self.kwargs = kwargs
        return response(MESSAGE)


class FakeClient:
    def __init__(self) -> None:
        self.responses = FakeResponses()


def test_respond_sends_tools_one_call_at_a_time_and_the_token_cap() -> None:
    client = FakeClient()
    model = OpenAIModel(cast(AsyncOpenAI, client), "gpt-5-mini", max_output_tokens=2000)
    items: list[dict[str, object]] = [{"role": "user", "content": "find the timeout"}]

    asyncio.run(model.respond(items))

    assert client.responses.kwargs == {
        "model": "gpt-5-mini",
        "instructions": INSTRUCTIONS,
        "input": items,
        "tools": TOOL_SCHEMAS,
        "parallel_tool_calls": False,
        "max_output_tokens": 2000,
    }
