import json

import pytest

from cognitive_agent import LLMPlanner, PlanValidationError

GOOD = {
    "goal": "g",
    "tasks": [
        {"id": "T1", "title": "a", "objective": "o", "priority": "high", "dependencies": [], "validation": "v"},
        {"id": "T2", "title": "b", "objective": "o", "priority": "low", "dependencies": ["T1"], "validation": "v"},
    ],
}
CYCLE = {**GOOD, "tasks": [{**GOOD["tasks"][0], "dependencies": ["T2"]}, GOOD["tasks"][1]]}


def scripted(*replies):
    calls = []
    it = iter(replies)

    def transport(messages):
        calls.append(messages)
        return next(it)

    transport.calls = calls
    return transport


def test_valid_response_used_directly():
    t = scripted(json.dumps(GOOD))
    plan = LLMPlanner(transport=t).plan("do something")
    assert [x.id for x in plan.tasks] == ["T1", "T2"] and len(t.calls) == 1


def test_fenced_json_is_accepted():
    plan = LLMPlanner(transport=scripted("```json\n" + json.dumps(GOOD) + "\n```")).plan("x")
    assert len(plan.tasks) == 2


def test_invalid_then_repaired():
    t = scripted("not json at all", json.dumps(GOOD))
    planner = LLMPlanner(transport=t)
    assert len(planner.plan("x").tasks) == 2
    assert len(t.calls) == 2 and "invalid" in t.calls[1][-1]["content"]
    assert not planner.used_fallback


def test_cycle_is_rejected_and_repaired():
    planner = LLMPlanner(transport=scripted(json.dumps(CYCLE), json.dumps(GOOD)))
    assert len(planner.plan("x").tasks) == 2


def test_falls_back_to_deterministic_after_retries():
    planner = LLMPlanner(transport=scripted("bad", "bad", "bad"), max_attempts=3)
    plan = planner.plan("Build an API")
    assert planner.used_fallback and len(plan.tasks) == 5


def test_raises_without_fallback():
    with pytest.raises(PlanValidationError):
        LLMPlanner(transport=scripted("bad", "bad"), max_attempts=2, fallback=False).plan("x")


def test_requires_configuration_without_transport(monkeypatch):
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError):
        LLMPlanner()
