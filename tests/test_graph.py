import pytest

from cognitive_agent import Plan, PlanValidationError, Planner, Task, critical_path, execution_waves, to_mermaid, validate_plan


def _task(i, deps=()):
    return Task(id=i, title=i, objective="o", dependencies=list(deps), validation="v")


def test_cycle_detected():
    plan = Plan(goal="g", tasks=[_task("A", ["B"]), _task("B", ["A"])])
    with pytest.raises(PlanValidationError, match="cycle"):
        validate_plan(plan)


def test_unknown_dependency_detected():
    with pytest.raises(PlanValidationError, match="unknown"):
        validate_plan(Plan(goal="g", tasks=[_task("A", ["Z"])]))


def test_duplicate_ids_detected():
    with pytest.raises(PlanValidationError, match="duplicate"):
        validate_plan(Plan(goal="g", tasks=[_task("A"), _task("A")]))


def test_self_dependency_detected():
    with pytest.raises(PlanValidationError):
        validate_plan(Plan(goal="g", tasks=[_task("A", ["A"])]))


def test_waves_expose_parallel_work():
    plan = Planner().plan("Train a model to forecast demand")
    waves = execution_waves(plan)
    assert waves[0] == ["T1"]
    assert waves[1] == ["T2", "T3"]


def test_critical_path_is_longest_chain():
    plan = Plan(goal="g", tasks=[_task("A"), _task("B", ["A"]), _task("C", ["A"]), _task("D", ["B"])])
    assert critical_path(plan) == ["A", "B", "D"]


def test_mermaid_contains_edges():
    out = to_mermaid(Planner().plan("Build an API"))
    assert out.startswith("graph TD") and "T1 --> T2" in out
