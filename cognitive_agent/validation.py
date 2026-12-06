"""Plan validation: every dependency must exist and the task graph must be acyclic."""
from .models import Plan


class PlanError(ValueError):
    pass


def validate_plan(plan: Plan) -> Plan:
    ids = [t.id for t in plan.tasks]
    if len(ids) != len(set(ids)):
        raise PlanError("task ids must be unique")
    known = set(ids)
    for t in plan.tasks:
        missing = [d for d in t.dependencies if d not in known]
        if missing:
            raise PlanError(f"{t.id} depends on unknown task(s): {', '.join(missing)}")
        if t.id in t.dependencies:
            raise PlanError(f"{t.id} depends on itself")

    # Kahn's algorithm: if we cannot order every task, there is a cycle.
    indegree = {t.id: len(t.dependencies) for t in plan.tasks}
    children = {i: [] for i in ids}
    for t in plan.tasks:
        for d in t.dependencies:
            children[d].append(t.id)
    ready = [i for i, n in indegree.items() if n == 0]
    ordered = 0
    while ready:
        node = ready.pop()
        ordered += 1
        for c in children[node]:
            indegree[c] -= 1
            if indegree[c] == 0:
                ready.append(c)
    if ordered != len(ids):
        raise PlanError("task dependencies contain a cycle")
    return plan
