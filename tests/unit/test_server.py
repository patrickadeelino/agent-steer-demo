import asyncio

from agent_steer_demo.loop import SKIPPED_OUTPUT, Item, ModelReply
from agent_steer_demo.server import ANSWER, ScriptedModel

TASK: Item = {"role": "user", "content": "find the timeout"}


def output(call_id: str, text: str) -> Item:
    return {"type": "function_call_output", "call_id": call_id, "output": text}


def respond(items: list[Item]) -> ModelReply:
    return asyncio.run(ScriptedModel().respond(items))


def test_scripted_model_reads_services_then_legacy_then_answers() -> None:
    first = respond([TASK])
    second = respond([TASK, output("call_1", "DEFAULT_TIMEOUT = 10")])
    third = respond([TASK, output("call_1", "x"), output("call_2", "y")])

    assert first.call is not None
    assert (first.call.name, first.call.arguments) == (
        "read_file",
        '{"path": "services/http.py"}',
    )
    assert second.call is not None
    assert second.call.arguments == '{"path": "legacy/http_client.py"}'
    assert (third.call, third.text) == (None, ANSWER)


def test_scripted_model_counts_a_skipped_call_as_a_step() -> None:
    reply = respond(
        [TASK, output("call_1", SKIPPED_OUTPUT), {"role": "user", "content": "x"}]
    )

    assert reply.call is not None
    assert reply.call.arguments == '{"path": "legacy/http_client.py"}'
