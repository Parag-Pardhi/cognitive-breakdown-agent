"""Optional LLM planner for any OpenAI-compatible /chat/completions endpoint.

Safety net: the model's JSON is parsed, validated against the Plan schema and the
dependency graph; on failure the error is sent back for a repair attempt, and after
`max_attempts` the planner falls back to the deterministic planner. Uses only the
standard library for HTTP. A `transport` callable can be injected for testing.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Callable

from pydantic import ValidationError

from .graph import PlanValidationError, validate_plan
from .models import Plan
from .planner import Planner

SYSTEM_PROMPT = (
    "You decompose a goal into an executable plan. Reply with ONLY a JSON object with keys: "
    "goal (string), assumptions (list of strings), tasks (list of objects with id like T1, title, objective, "
    "priority one of low|medium|high|critical, dependencies list of task ids, validation string, days estimated working days as a positive number), "
    "risks (list of strings), success_criteria (list of strings). Task dependencies must form an acyclic graph "
    "and reference only ids that exist."
)

Transport = Callable[[list[dict]], str]


def http_transport(base_url: str, api_key: str, model: str, timeout: int = 60) -> Transport:
    def send(messages: list[dict]) -> str:
        body = json.dumps({"model": model, "messages": messages, "temperature": 0.2}).encode()
        req = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - user-configured endpoint
            return json.loads(resp.read())["choices"][0]["message"]["content"]

    return send


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model output")
    return json.loads(text[start : end + 1])


class LLMPlanner:
    def __init__(self, transport: Transport | None = None, max_attempts: int = 3, fallback: bool = True):
        if transport is None:
            url, key, model = os.getenv("LLM_BASE_URL"), os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL")
            if not (url and key and model):
                raise RuntimeError("Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL to use LLM mode")
            transport = http_transport(url, key, model)
        self.transport = transport
        self.max_attempts = max_attempts
        self.fallback = fallback
        self.last_error: str | None = None
        self.used_fallback = False

    def plan(self, goal: str) -> Plan:
        goal = goal.strip()
        if not goal:
            raise ValueError("goal cannot be empty")
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": f"Goal: {goal}"}]
        for _ in range(self.max_attempts):
            raw = ""
            try:
                raw = self.transport(messages)
                plan = Plan.model_validate(_extract_json(raw))
                validate_plan(plan)
                self.used_fallback = False
                return plan
            except (ValueError, ValidationError, PlanValidationError, KeyError, OSError) as exc:
                self.last_error = str(exc)
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"That was invalid: {exc}. Reply again with ONLY the corrected JSON."},
                ]
        if self.fallback:
            self.used_fallback = True
            return Planner().plan(goal)
        raise PlanValidationError(f"model failed to return a valid plan: {self.last_error}")
