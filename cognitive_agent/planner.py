"""Deterministic planner: picks a decomposition template from the goal text.

No network or API key is needed. The templates encode common engineering workflows;
they are a transparent baseline, and the LLM planner (see llm.py) is the open-ended mode.
"""
from __future__ import annotations

import re

from .graph import validate_plan
from .models import Plan, Task

_DOMAINS = {
    "data_ml": ("model", "machine learning", "ml", "train", "predict", "forecast", "classifier", "dataset", "rag", "nlp", "embedding"),
    "research": ("research", "analyse", "analyze", "compare", "study", "survey", "investigate", "report on", "literature"),
}


def detect_domain(goal: str) -> str:
    text = goal.lower()
    for domain, words in _DOMAINS.items():
        if any(re.search(rf"\b{re.escape(w)}", text) for w in words):
            return domain
    return "software"


def _software(goal: str) -> list[Task]:
    return [
        Task(id="T1", title="Clarify requirements", objective=f"Define scope, users, constraints, and measurable outcomes for: {goal}", priority="critical", validation="Requirements and success criteria are explicit."),
        Task(id="T2", title="Design solution", objective="Choose architecture, interfaces, data flow, dependencies, and security boundaries.", priority="high", dependencies=["T1"], validation="Architecture can be explained with a component/data-flow diagram."),
        Task(id="T3", title="Implement core capability", objective="Build the smallest working implementation that satisfies the approved design.", priority="high", dependencies=["T2"], validation="Core workflow completes successfully with representative inputs."),
        Task(id="T4", title="Test and harden", objective="Add unit/integration tests, input validation, failure handling, logging, and security checks.", priority="high", dependencies=["T3"], validation="Tests pass and expected failure paths are covered."),
        Task(id="T5", title="Deploy and observe", objective="Package the application, document deployment, and add health checks/observability.", priority="medium", dependencies=["T4"], validation="A clean environment can deploy and expose a health check."),
    ]


def _data_ml(goal: str) -> list[Task]:
    return [
        Task(id="T1", title="Define problem and success metric", objective=f"State the prediction/retrieval task, target metric and acceptance threshold for: {goal}", priority="critical", validation="One primary metric and a pass/fail threshold are written down."),
        Task(id="T2", title="Collect and audit data", objective="Gather data, check quality, leakage, class balance and licensing, and create train/validation/test splits.", priority="high", dependencies=["T1"], validation="Data audit notes exist and splits are reproducible."),
        Task(id="T3", title="Build evaluation harness", objective="Implement the metric computation and a fixed evaluation set before modelling.", priority="high", dependencies=["T1"], validation="Harness runs end to end on a dummy model."),
        Task(id="T4", title="Train a baseline", objective="Train the simplest reasonable baseline and record its score.", priority="high", dependencies=["T2", "T3"], validation="Baseline score is logged with the exact data and code version."),
        Task(id="T5", title="Iterate and error-analyse", objective="Improve the model guided by error analysis; keep only changes that beat the baseline on validation data.", priority="medium", dependencies=["T4"], validation="Improvement is measured on held-out data, not the training set."),
        Task(id="T6", title="Package, deploy and monitor", objective="Serve the model, add input validation, and monitor drift and latency.", priority="medium", dependencies=["T5"], validation="A clean environment serves predictions and exposes health and drift metrics."),
    ]


def _research(goal: str) -> list[Task]:
    return [
        Task(id="T1", title="Frame the question", objective=f"Turn the goal into specific questions and scope limits: {goal}", priority="critical", validation="Questions are specific and answerable."),
        Task(id="T2", title="Gather sources", objective="Collect primary and reputable secondary sources and record where each came from.", priority="high", dependencies=["T1"], validation="Every source has a recorded origin and date."),
        Task(id="T3", title="Define comparison criteria", objective="Decide the criteria used to judge or compare findings before reading results.", priority="medium", dependencies=["T1"], validation="Criteria are written before analysis begins."),
        Task(id="T4", title="Analyse and synthesise", objective="Apply the criteria to the sources and note disagreements and gaps.", priority="high", dependencies=["T2", "T3"], validation="Each claim traces back to at least one source."),
        Task(id="T5", title="Write and review", objective="Draft conclusions with stated limits and have them checked by a second reader.", priority="medium", dependencies=["T4"], validation="Reviewer cannot find an unsupported claim."),
    ]


_TEMPLATES = {"software": _software, "data_ml": _data_ml, "research": _research}

_RISKS = {
    "software": ["Unclear requirements can cause rework.", "External APIs or infrastructure may introduce availability and cost constraints.", "Security and privacy requirements must be reviewed before production deployment."],
    "data_ml": ["Data leakage can inflate metrics.", "Training data may not match production data.", "Model quality can drift after deployment."],
    "research": ["Sources may be biased or outdated.", "Scope can expand beyond what can be reviewed.", "Conclusions may be stated more strongly than the evidence allows."],
}


class Planner:
    """Break a goal into a validated, dependency-aware execution plan."""

    def plan(self, goal: str) -> Plan:
        goal = goal.strip()
        if not goal:
            raise ValueError("goal cannot be empty")
        domain = detect_domain(goal)
        plan = Plan(
            goal=goal,
            assumptions=["The requester can provide required credentials and external dependencies.", "Production requirements may require additional domain-specific controls."],
            tasks=_TEMPLATES[domain](goal),
            risks=_RISKS[domain],
            success_criteria=["Every task has an explicit validation check.", "Dependencies form an acyclic execution order.", "The result is reproducible from documented steps."],
        )
        validate_plan(plan)
        return plan
