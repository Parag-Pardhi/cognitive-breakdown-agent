# Cognitive Breakdown Agent

![CI](https://github.com/Parag-Pardhi/cognitive-breakdown-agent/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![License](https://img.shields.io/badge/license-MIT-green)

Turns a complex goal into a **validated task graph**: tasks with priorities, dependencies and per-task validation checks, plus risks and success criteria. The graph is checked for unknown dependencies, duplicate ids and cycles, then analysed to show what can run in parallel and which chain of tasks sets the minimum duration.

Two planning modes share one schema and one validator:

| Mode | Needs | Behaviour |
|------|-------|-----------|
| `deterministic` (default) | nothing | Picks a template (software, data/ML, research) from the goal text. Fast, reproducible, no API key. |
| `llm` | any OpenAI-compatible endpoint | The model proposes the plan as JSON. Output is schema- and graph-validated, repaired with error feedback on failure, and falls back to the deterministic planner if it keeps failing. |

## Why validation matters

LLM plans often look right but contain a cycle, a reference to a task that does not exist, or a dependency that is silently dropped. Here every plan, whoever produced it, goes through the same checks before it is returned, so downstream code can trust the structure.

## Architecture

```mermaid
flowchart LR
    G[Goal] --> M{Mode}
    M -->|deterministic| T[Domain template]
    M -->|llm| L[LLM JSON plan]
    L --> V
    T --> V[Schema + graph validation]
    V -->|invalid| R[Repair prompt, up to N tries]
    R --> L
    R -->|still invalid| T
    V -->|valid| A[Waves + critical path]
    A --> O[JSON / Markdown / Mermaid]
```

## Quick start

```bash
git clone https://github.com/Parag-Pardhi/cognitive-breakdown-agent.git
cd cognitive-breakdown-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m cognitive_agent "Train a model to forecast demand" --format markdown
python -m cognitive_agent "Build a REST API with authentication" --format mermaid
```

Example (`--format markdown`) ends with the execution order the graph implies:

```
## Execution order
1. T1
2. T2, T3  (parallel)
3. T4
4. T5
5. T6

Critical path: T1 -> T2 -> T4 -> T5 -> T6
```

### LLM mode

```bash
export LLM_BASE_URL=https://api.openai.com/v1   # any OpenAI-compatible endpoint
export LLM_API_KEY=...                            # never commit this
export LLM_MODEL=...
python -m cognitive_agent "Migrate our billing system to event sourcing" --mode llm
```

The LLM client uses only the standard library. Its behaviour (valid output, fenced JSON, repair after bad JSON or a cycle, fallback, no-fallback error) is covered by tests that use a scripted fake transport. It has **not** been run against a live provider in this repository's CI, so treat live-endpoint behaviour as untested.

## Python API

```python
from cognitive_agent import Planner, execution_waves, critical_path

plan = Planner().plan("Launch a production FastAPI service")
print(execution_waves(plan))   # [['T1'], ['T2'], ...]
print(critical_path(plan))
```

## Project layout

```
cognitive_agent/
  models.py    # Pydantic schemas: Task, Plan
  graph.py     # validation, execution waves, critical path, Mermaid export
  planner.py   # deterministic domain templates
  llm.py       # OpenAI-compatible planner with repair loop and fallback
  __main__.py  # CLI
tests/         # 22 tests: templates, graph analysis, LLM repair/fallback
```

## Testing

```bash
pytest -q
```

## Limitations

- Deterministic mode uses three fixed templates chosen by keyword; it is a transparent baseline, not open-ended reasoning.
- Critical path counts tasks, not durations; tasks have no time estimates yet.
- Plans are not executed; this project produces and validates them.

## License

MIT
