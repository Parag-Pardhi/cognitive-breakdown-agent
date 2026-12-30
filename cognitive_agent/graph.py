"""Dependency-graph validation and analysis for plans."""
from __future__ import annotations

from collections import defaultdict, deque

from .models import Plan


class PlanValidationError(ValueError):
    """Raised when a plan is structurally invalid (duplicate ids, unknown deps, cycles)."""


def validate_plan(plan: Plan) -> None:
    ids = [t.id for t in plan.tasks]
    if not ids:
        raise PlanValidationError("plan has no tasks")
    if len(ids) != len(set(ids)):
        raise PlanValidationError("duplicate task ids")
    known = set(ids)
    for task in plan.tasks:
        for dep in task.dependencies:
            if dep not in known:
                raise PlanValidationError(f"{task.id} depends on unknown task {dep}")
            if dep == task.id:
                raise PlanValidationError(f"{task.id} depends on itself")
    execution_waves(plan)  # raises on cycles


def execution_waves(plan: Plan) -> list[list[str]]:
    """Group tasks into waves; every task in a wave can run in parallel once earlier waves finish."""
    indegree = {t.id: len(set(t.dependencies)) for t in plan.tasks}
    children: dict[str, list[str]] = defaultdict(list)
    for t in plan.tasks:
        for dep in set(t.dependencies):
            children[dep].append(t.id)
    ready = deque(sorted(i for i, d in indegree.items() if d == 0))
    waves, seen = [], 0
    while ready:
        wave = list(ready)
        ready.clear()
        waves.append(wave)
        seen += len(wave)
        nxt = []
        for tid in wave:
            for child in children[tid]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    nxt.append(child)
        ready.extend(sorted(nxt))
    if seen != len(plan.tasks):
        raise PlanValidationError("dependency cycle detected")
    return waves


def critical_path(plan: Plan) -> list[str]:
    """Longest dependency chain: the sequence that sets the minimum duration, however many people help.

    Measured in days if every task has an estimate, otherwise in number of tasks.
    """
    by_id = {t.id: t for t in plan.tasks}
    timed = all(t.days is not None for t in plan.tasks)
    memo: dict[str, tuple[float, list[str]]] = {}

    def longest(tid: str) -> tuple[float, list[str]]:
        if tid not in memo:
            task = by_id[tid]
            length, path = max((longest(d) for d in task.dependencies), key=lambda x: x[0], default=(0, []))
            memo[tid] = (length + (task.days if timed else 1), path + [tid])
        return memo[tid]

    return max((longest(t.id) for t in plan.tasks), key=lambda x: x[0])[1]


def critical_path_days(plan: Plan) -> float | None:
    """Shortest possible duration in days, or None unless every task has an estimate."""
    if any(t.days is None for t in plan.tasks):
        return None
    days = {t.id: t.days for t in plan.tasks}
    return sum(days[tid] for tid in critical_path(plan))


def to_mermaid(plan: Plan) -> str:
    lines = ["graph TD"]
    for t in plan.tasks:
        title = t.title.replace('"', "'")
        lines.append(f'    {t.id}["{t.id}: {title}"]')
    for t in plan.tasks:
        for dep in t.dependencies:
            lines.append(f"    {dep} --> {t.id}")
    return "\n".join(lines)
