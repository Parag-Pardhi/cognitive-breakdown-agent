"""The LLM planner's generate/validate/repair loop as a LangGraph state graph.

Same prompt, parser, validator and fallback as llm.py; only the orchestration differs.
Needs the optional extra: pip install -e ".[langgraph]"
"""
from __future__ import annotations

import operator
from typing import Annotated, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from .graph import PlanValidationError, validate_plan
from .llm import SYSTEM_PROMPT, LLMPlanner, _extract_json
from .models import Plan
from .planner import Planner


class PlannerState(TypedDict):
    goal: str
    messages: Annotated[list[dict], operator.add]  # nodes return new messages; the reducer appends them
    raw: str
    error: Optional[str]
    attempts: int
    plan: Optional[Plan]
    used_fallback: bool


class LangGraphPlanner(LLMPlanner):
    """Drop-in alternative to LLMPlanner with the control flow expressed as a graph."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.graph = self._build()

    def _generate(self, state: PlannerState) -> dict:
        update = {"attempts": state["attempts"] + 1, "raw": "", "error": None}
        try:
            update["raw"] = self.transport(state["messages"])
        except (ValueError, KeyError, OSError) as exc:
            update["error"] = str(exc)
        return update

    def _validate(self, state: PlannerState) -> dict:
        if state["error"] is not None:  # the model call itself failed
            return {}
        try:
            plan = Plan.model_validate(_extract_json(state["raw"]))
            validate_plan(plan)
        except ValueError as exc:  # includes JSON, pydantic and PlanValidationError failures
            return {"error": str(exc)}
        return {"plan": plan}

    def _repair(self, state: PlannerState) -> dict:
        return {
            "messages": [
                {"role": "assistant", "content": state["raw"]},
                {"role": "user", "content": f"That was invalid: {state['error']}. Reply again with ONLY the corrected JSON."},
            ]
        }

    def _fallback(self, state: PlannerState) -> dict:
        return {"plan": Planner().plan(state["goal"]), "used_fallback": True}

    def _route(self, state: PlannerState) -> Literal["done", "repair", "fallback"]:
        if state["plan"] is not None:
            return "done"
        if state["attempts"] < self.max_attempts:
            return "repair"
        return "fallback" if self.fallback else "done"

    def _build(self):
        builder = StateGraph(PlannerState)
        builder.add_node("generate", self._generate)
        builder.add_node("validate", self._validate)
        builder.add_node("repair", self._repair)
        builder.add_node("fallback", self._fallback)
        builder.add_edge(START, "generate")
        builder.add_edge("generate", "validate")
        builder.add_conditional_edges("validate", self._route, {"done": END, "repair": "repair", "fallback": "fallback"})
        builder.add_edge("repair", "generate")
        builder.add_edge("fallback", END)
        return builder.compile()

    def plan(self, goal: str) -> Plan:
        goal = goal.strip()
        if not goal:
            raise ValueError("goal cannot be empty")
        state = self.graph.invoke(
            {
                "goal": goal,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": f"Goal: {goal}"}],
                "raw": "",
                "error": None,
                "attempts": 0,
                "plan": None,
                "used_fallback": False,
            },
            # Three steps per attempt, so max_attempts (not LangGraph's limit) decides when to stop.
            {"recursion_limit": 3 * self.max_attempts + 5},
        )
        self.used_fallback = state["used_fallback"]
        self.last_error = state["error"]
        if state["plan"] is None:
            raise PlanValidationError(f"model failed to return a valid plan: {self.last_error}")
        return state["plan"]
