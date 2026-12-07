import pytest

from cognitive_agent import Planner, detect_domain


def test_plan_has_dependencies_in_order():
    plan = Planner().plan("Build a secure API")
    assert plan.goal == "Build a secure API"
    assert [task.id for task in plan.tasks] == ["T1", "T2", "T3", "T4", "T5"]
    assert plan.tasks[1].dependencies == ["T1"]
    assert plan.tasks[-1].dependencies == ["T4"]


def test_empty_goal_rejected():
    with pytest.raises(ValueError):
        Planner().plan("   ")


@pytest.mark.parametrize(
    "goal,domain",
    [
        ("Build a REST API with authentication", "software"),
        ("Train a model to forecast demand", "data_ml"),
        ("Build an enterprise RAG application", "data_ml"),
        ("Compare vector databases for our use case", "research"),
        ("Improve storage leverage in our billing system", "software"),  # 'rag' inside words must not match
    ],
)
def test_domain_detection(goal, domain):
    assert detect_domain(goal) == domain


def test_every_template_produces_valid_plan():
    for goal in ("Build a web app", "Train a classifier", "Research battery chemistry"):
        plan = Planner().plan(goal)
        assert all(t.validation for t in plan.tasks)
