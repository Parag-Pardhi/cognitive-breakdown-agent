import random
import sys

import pytest
from pydantic import ValidationError

from cognitive_agent import LLMPlanner, Plan, Planner, Task, critical_path, critical_path_days
from cognitive_agent.__main__ import main


def _task(i, days=None, deps=()):
    return Task(id=i, title=i, objective="o", dependencies=list(deps), validation="v", days=days)


# B-C-D has more tasks; E alone takes longer.
LONG = [("A", 1, []), ("B", 1, ["A"]), ("C", 1, ["B"]), ("D", 1, ["C"]), ("E", 5, ["A"])]


def _run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["cognitive_agent", *args])
    main()


def test_critical_path_uses_days_not_task_count():
    plan = Plan(goal="g", tasks=[_task(*t) for t in LONG])
    assert critical_path(plan) == ["A", "E"] and critical_path_days(plan) == 6


def test_a_missing_estimate_falls_back_to_task_count():
    plan = Plan(goal="g", tasks=[_task(i, None if i == "C" else d, deps) for i, d, deps in LONG])
    assert critical_path(plan) == ["A", "B", "C", "D"] and critical_path_days(plan) is None


def test_matches_every_chain_enumerated():
    rng = random.Random(0)
    for _ in range(200):
        tasks = [_task(str(i), rng.randint(1, 9), [str(j) for j in range(i) if rng.random() < 0.4]) for i in range(8)]
        plan, by_id = Plan(goal="g", tasks=tasks), {t.id: t for t in tasks}

        def chains(t):
            yield t.days
            for dep in t.dependencies:
                yield from (t.days + rest for rest in chains(by_id[dep]))

        assert critical_path_days(plan) == max(length for t in tasks for length in chains(t))


@pytest.mark.parametrize("days", [0, -1, float("inf"), float("nan"), "soon"])
def test_bad_estimates_are_rejected(days):
    with pytest.raises(ValidationError):
        _task("A", days)


def test_llm_plan_with_a_bad_estimate_is_repaired():
    good = Plan(goal="g", tasks=[_task("T1", 2)]).model_dump_json()
    replies, seen = [good.replace("2.0", "-2.0"), good], []

    def transport(messages):
        seen.append(list(messages))
        return replies[len(seen) - 1]

    planner = LLMPlanner(transport=transport)
    assert critical_path_days(planner.plan("g")) == 2
    assert len(seen) == 2 and "greater than 0" in seen[1][-1]["content"] and not planner.used_fallback


def test_templates_do_not_invent_estimates():
    assert all(t.days is None for t in Planner().plan("Train a classifier").tasks)


def test_cli_estimates(monkeypatch, capsys):
    _run(monkeypatch, "Train a model", "--format", "markdown", "--days", "T1=1,T2=2,T3=5,T4=2,T5=3,T6=1.5")
    out = capsys.readouterr().out
    assert "Estimate: 5 days" in out and "Critical path (12.5 days): T1 -> T3 -> T4 -> T5 -> T6" in out


def test_cli_without_estimates_is_unchanged(monkeypatch, capsys):
    _run(monkeypatch, "Build an API")
    assert '"days"' not in capsys.readouterr().out


@pytest.mark.parametrize("value", ["T9=1", "T1=0", "T1", "T1=x"])
def test_cli_rejects_bad_estimates(monkeypatch, capsys, value):
    with pytest.raises(SystemExit):
        _run(monkeypatch, "Build an API", "--days", value)
    assert "--days" in capsys.readouterr().err
