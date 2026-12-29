import json

import pytest

pytest.importorskip("langgraph")

from cognitive_agent import LLMPlanner, PlanValidationError
from cognitive_agent.langgraph_planner import LangGraphPlanner

from test_llm import CYCLE, GOOD

GOOD_JSON, CYCLE_JSON = json.dumps(GOOD), json.dumps(CYCLE)
UNKNOWN_DEP = json.dumps({**GOOD, "tasks": [{**GOOD["tasks"][0], "dependencies": ["T9"]}]})


def scripted(*replies):
    """Fake model: returns replies in order, raising any that are exceptions. Records each prompt."""
    calls, it = [], iter(replies)

    def transport(messages):
        calls.append([dict(m) for m in messages])
        reply = next(it)
        if isinstance(reply, Exception):
            raise reply
        return reply

    transport.calls = calls
    return transport


@pytest.mark.parametrize(
    "replies",
    [
        (GOOD_JSON,),
        ("not json", GOOD_JSON),
        (CYCLE_JSON, UNKNOWN_DEP, GOOD_JSON),
        (OSError("connection refused"), GOOD_JSON),
        ("bad", CYCLE_JSON, "bad"),
    ],
    ids=["valid", "repair-json", "repair-twice", "network-error", "fallback"],
)
def test_matches_the_plain_python_planner(replies):
    plain_t, graph_t = scripted(*replies), scripted(*replies)
    plain, graph = LLMPlanner(transport=plain_t), LangGraphPlanner(transport=graph_t)
    assert graph.plan("Build an API") == plain.plan("Build an API")
    assert graph_t.calls == plain_t.calls  # identical prompts, including repair feedback
    assert graph.used_fallback == plain.used_fallback


def test_node_path_for_one_repair():
    planner = LangGraphPlanner(transport=scripted(CYCLE_JSON, GOOD_JSON))
    start = {"goal": "g", "messages": [], "raw": "", "error": None, "attempts": 0, "plan": None, "used_fallback": False}
    path = [node for step in planner.graph.stream(start, stream_mode="updates") for node in step]
    assert path == ["generate", "validate", "repair", "generate", "validate"]


def test_raises_without_fallback():
    planner = LangGraphPlanner(transport=scripted("bad", "bad"), max_attempts=2, fallback=False)
    with pytest.raises(PlanValidationError):
        planner.plan("x")


def test_many_attempts_do_not_hit_the_recursion_limit():
    planner = LangGraphPlanner(transport=scripted(*["bad"] * 40), max_attempts=40)
    planner.plan("Build an API")
    assert planner.used_fallback


def test_planner_can_be_reused_after_a_fallback():
    planner = LangGraphPlanner(transport=scripted("bad", GOOD_JSON), max_attempts=1)
    planner.plan("Build an API")
    assert planner.used_fallback
    assert len(planner.plan("Build an API").tasks) == 2
    assert not planner.used_fallback


def test_empty_goal_rejected():
    with pytest.raises(ValueError):
        LangGraphPlanner(transport=scripted()).plan("  ")
