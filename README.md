# Cognitive Breakdown Agent

A small, dependency-free **task decomposition tool**: give it a goal and it returns a
structured plan (tasks, priorities, dependencies, validation checks, risks) as validated JSON
or Markdown.

## What it does today
- Turns a goal into a **five-step engineering plan** (clarify, design, implement, test, deploy).
- Every task has a priority, dependencies and a validation check.
- Output is a Pydantic model, so it is always valid, structured JSON.
- **Validates the dependency graph**: unknown dependencies, self-dependencies, duplicate ids and
  cycles are rejected (`validate_plan`).
- CLI with JSON and Markdown output.

## What it does not do (yet)
- The plan is a **fixed template**: the goal text is placed into the first task, but the steps do
  not change with the goal.
- There is **no LLM planning mode**. `.env.example` only reserves settings for a future adapter.
- It does not execute tasks or call external tools, so it is a planner, not an autonomous agent.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m cognitive_agent "Build an enterprise RAG application"
python -m cognitive_agent "Launch a FastAPI service" --format markdown
```

## Architecture
`CLI -> Planner (template) -> Pydantic schema -> dependency validation -> JSON / Markdown`

## Testing
```bash
pytest -q        # 12 tests: planner, schema, validation (cycles, unknown ids), CLI output
```

## Roadmap
1. LLM adapter (OpenAI-compatible) that proposes tasks, then passes them through `validate_plan`.
2. Goal-aware templates for common project types.
3. Evaluation set to score plan quality.
