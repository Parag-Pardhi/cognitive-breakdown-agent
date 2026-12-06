import json
import subprocess
import sys

import pytest

from cognitive_agent import Plan, PlanError, Planner, Task, validate_plan


def task(i, deps=()):
    return Task(id=i, title=i, objective="o", dependencies=list(deps), validation="v")


def plan(*tasks):
    return Plan(goal="g", tasks=list(tasks))


def test_default_plan_is_valid_and_acyclic():
    p = Planner().plan("Build a secure API")
    assert validate_plan(p) is p


def test_unknown_dependency_rejected():
    with pytest.raises(PlanError, match="unknown"):
        validate_plan(plan(task("A", ["Z"])))


def test_self_dependency_rejected():
    with pytest.raises(PlanError, match="itself"):
        validate_plan(plan(task("A", ["A"])))


def test_cycle_rejected():
    with pytest.raises(PlanError, match="cycle"):
        validate_plan(plan(task("A", ["B"]), task("B", ["A"])))


def test_longer_cycle_rejected():
    with pytest.raises(PlanError, match="cycle"):
        validate_plan(plan(task("A", ["C"]), task("B", ["A"]), task("C", ["B"])))


def test_duplicate_ids_rejected():
    with pytest.raises(PlanError, match="unique"):
        validate_plan(plan(task("A"), task("A")))


def test_diamond_dependencies_are_valid():
    validate_plan(plan(task("A"), task("B", ["A"]), task("C", ["A"]), task("D", ["B", "C"])))


def run_cli(*args):
    return subprocess.run([sys.executable, "-m", "cognitive_agent", *args], capture_output=True, text=True)


def test_cli_json_output_matches_schema():
    out = run_cli("Launch a FastAPI service")
    assert out.returncode == 0
    parsed = Plan.model_validate(json.loads(out.stdout))
    assert parsed.goal == "Launch a FastAPI service" and len(parsed.tasks) == 5


def test_cli_markdown_output():
    out = run_cli("Launch a FastAPI service", "--format", "markdown")
    assert out.returncode == 0 and "## T1: Clarify requirements" in out.stdout and "## Risks" in out.stdout


def test_goal_whitespace_is_trimmed():
    assert Planner().plan("  ship it  ").goal == "ship it"
