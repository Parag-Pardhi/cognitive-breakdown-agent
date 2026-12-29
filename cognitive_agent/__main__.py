import argparse

from . import LLMPlanner, Planner, critical_path, execution_waves, to_mermaid


def main() -> None:
    parser = argparse.ArgumentParser(prog="cognitive_agent", description="Break a complex goal into a validated task graph")
    parser.add_argument("goal", help="Complex goal to decompose")
    parser.add_argument("--format", choices=["json", "markdown", "mermaid"], default="json")
    parser.add_argument("--mode", choices=["deterministic", "llm", "langgraph"], default="deterministic")
    args = parser.parse_args()

    if args.mode == "langgraph":
        try:
            from .langgraph_planner import LangGraphPlanner
        except ImportError:
            parser.error('langgraph mode needs: pip install -e ".[langgraph]"')
        planner = LangGraphPlanner()
    else:
        planner = LLMPlanner() if args.mode == "llm" else Planner()
    plan = planner.plan(args.goal)
    if getattr(planner, "used_fallback", False):
        print("note: LLM output was invalid; used deterministic fallback plan\n")

    if args.format == "json":
        print(plan.model_dump_json(indent=2))
    elif args.format == "mermaid":
        print(to_mermaid(plan))
    else:
        print(f"# {plan.goal}\n")
        for task in plan.tasks:
            deps = ", ".join(task.dependencies) or "none"
            print(f"## {task.id}: {task.title} ({task.priority})")
            print(task.objective)
            print(f"Dependencies: {deps}")
            print(f"Validation: {task.validation}\n")
        print("## Execution order")
        for i, wave in enumerate(execution_waves(plan), 1):
            print(f"{i}. {', '.join(wave)}" + ("  (parallel)" if len(wave) > 1 else ""))
        print(f"\nCritical path: {' -> '.join(critical_path(plan))}\n")
        print("## Risks")
        for risk in plan.risks:
            print(f"- {risk}")


if __name__ == "__main__":
    main()
