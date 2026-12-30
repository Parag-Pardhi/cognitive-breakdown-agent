# Cognitive Breakdown Agent

![CI](https://github.com/Parag-Pardhi/cognitive-breakdown-agent/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![License](https://img.shields.io/badge/license-MIT-green)

Turns a complex goal into a **validated task graph**: tasks with priorities, dependencies and per-task validation checks, plus risks and success criteria. The graph is checked for unknown dependencies, duplicate ids and cycles, then analysed to show what can run in parallel and which chain of tasks sets the minimum duration.

Three planning modes share one schema and one validator:

| Mode | Needs | Behaviour |
|------|-------|-----------|
| `deterministic` (default) | nothing | Picks a template (software, data/ML, research) from the goal text. Fast, reproducible, no API key. |
| `llm` | any OpenAI-compatible endpoint | The model proposes the plan as JSON. Output is schema- and graph-validated, repaired with error feedback on failure, and falls back to the deterministic planner if it keeps failing. |
| `langgraph` | the same endpoint, plus the `langgraph` extra | Same prompt, validation, repair and fallback as `llm`, orchestrated as a LangGraph state graph. |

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

### Time estimates

Each task can have an optional `days` estimate. When every task has one, the critical path is the chain that takes the longest, not the one with the most tasks:

```bash
python -m cognitive_agent "Train a model" --format markdown --days T1=1,T2=2,T3=5,T4=2,T5=3,T6=1.5
```

```
Critical path (12.5 days): T1 -> T3 -> T4 -> T5 -> T6
```

If any estimate is missing, it goes back to counting tasks and shows no total. The LLM modes ask the model for estimates; the templates have none, because any number would be made up. A zero, negative or non-numeric estimate from a model fails validation and is sent back for repair.

### LLM mode

```bash
export LLM_BASE_URL=https://api.openai.com/v1   # any OpenAI-compatible endpoint
export LLM_API_KEY=...                            # never commit this
export LLM_MODEL=...
python -m cognitive_agent "Migrate our billing system to event sourcing" --mode llm
```

The LLM client uses only the standard library. Its behaviour (valid output, fenced JSON, repair after bad JSON or a cycle, fallback, no-fallback error) is covered by tests that use a scripted fake transport. It has **not** been run against a live provider in this repository's CI, so treat live-endpoint behaviour as untested.

### LangGraph mode

```bash
pip install -e ".[langgraph]"
python -m cognitive_agent "Migrate our billing system to event sourcing" --mode langgraph
```

```mermaid
flowchart LR
    S([start]) --> generate --> validate
    validate -->|valid| E([end])
    validate -->|invalid, attempts left| repair --> generate
    validate -->|attempts used up| fallback --> E
```

Needs Python 3.11+ (the other modes run on 3.10). It uses the same environment variables as LLM mode. State (messages, attempts, last error, plan) is a typed dict, repair messages are appended by a reducer, and one conditional edge decides between finishing, repairing and falling back. Tests run both planners on the same scripted replies and check that they send identical prompts and return identical plans. The plain-Python `llm` mode stays as the dependency-free option.

## Python API

```python
from cognitive_agent import Planner, execution_waves, critical_path

plan = Planner().plan("Launch a production FastAPI service")
print(execution_waves(plan))   # [['T1'], ['T2'], ...]
print(critical_path(plan))
# critical_path_days(plan) gives the total once every task has an estimate, otherwise None
```

## Project layout

```
cognitive_agent/
  models.py    # Pydantic schemas: Task, Plan
  graph.py     # validation, execution waves, critical path, Mermaid export
  planner.py   # deterministic domain templates
  llm.py       # OpenAI-compatible planner with repair loop and fallback
  langgraph_planner.py  # the same loop as a LangGraph state graph (optional extra)
  __main__.py  # CLI
tests/         # 48 tests: templates, graph analysis, estimates, LLM repair/fallback, LangGraph parity
```

## Testing

```bash
pytest -q
```

## Limitations

- Deterministic mode uses three fixed templates chosen by keyword; it is a transparent baseline, not open-ended reasoning.
- The critical path in days assumes enough people for all parallel work, so it is the shortest possible duration, not a forecast. It is only as good as the estimates.
- Estimates from a live model have not been tested or compared with real durations.
- Plans are not executed; this project produces and validates them.

## License

MIT
