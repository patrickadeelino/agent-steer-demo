"""The loop's Model backed by the OpenAI Responses API."""

from typing import cast

from openai import AsyncOpenAI
from openai.types.responses import (
    Response,
    ResponseFunctionToolCall,
    ResponseInputParam,
    ToolParam,
)

from agent_steer_demo.loop import Item, ModelReply, ToolCall
from agent_steer_demo.tools import TOOL_SCHEMAS

INSTRUCTIONS = (
    "You investigate a code repository with the list_files and read_file tools. "
    "Answer in two or three sentences, naming the file and the value you found."
)


class OpenAIModel:
    def __init__(self, client: AsyncOpenAI, model: str, max_output_tokens: int) -> None:
        self.client = client
        self.model = model
        self.max_output_tokens = max_output_tokens

    async def respond(self, items: list[Item]) -> ModelReply:
        response = await self.client.responses.create(
            model=self.model,
            instructions=INSTRUCTIONS,
            input=cast(ResponseInputParam, items),
            tools=cast(list[ToolParam], TOOL_SCHEMAS),
            parallel_tool_calls=False,
            max_output_tokens=self.max_output_tokens,
        )
        return to_reply(response)


def to_reply(response: Response) -> ModelReply:
    """Every output item goes back as a dict, reasoning included; at most one call."""
    if response.status != "completed":
        details = response.incomplete_details
        reason = details.reason if details is not None else response.status
        raise RuntimeError(f"model response {response.status}: {reason}")
    output: list[Item] = [
        item.model_dump(exclude_none=True) for item in response.output
    ]
    for item in response.output:
        if isinstance(item, ResponseFunctionToolCall):
            return ModelReply(output, ToolCall(item.call_id, item.name, item.arguments))
    return ModelReply(output, None, response.output_text)
