import argparse

from . import LLMPlanner, Plan, Planner, critical_path, critical_path_days, execution_waves, to_mermaid


def _estimates(text: str) -> dict[str, float]:
    try:
        return {tid.strip(): float(days) for tid, days in (item.split("=") for item in text.split(","))}
    except ValueError:
        raise argparse.ArgumentTypeError("use the form T1=2,T2=0.5") from None


def main() -> None:
    parser = argparse.ArgumentParser(prog="cognitive_agent", description="Break a complex goal into a validated task graph")
    parser.add_argument("goal", help="Complex goal to decompose")
    parser.add_argument("--format", choices=["json", "markdown", "mermaid"], default="json")
    parser.add_argument("--mode", choices=["deterministic", "llm", "langgraph"], default="deterministic")
    parser.add_argument("--days", type=_estimates, default={}, metavar="T1=2,T2=0.5", help="Your own estimates in working days, by task id")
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

    if args.days:
        unknown = sorted(args.days.keys() - {t.id for t in plan.tasks})
        if unknown:
            parser.error(f"--days names unknown tasks: {', '.join(unknown)}")
        data = plan.model_dump()
        for task in data["tasks"]:
            task["days"] = args.days.get(task["id"], task["days"])
        try:
            plan = Plan.model_validate(data)
        except ValueError:
            parser.error("--days needs positive numbers")

    if args.format == "json":
        print(plan.model_dump_json(indent=2, exclude_none=True))
    elif args.format == "mermaid":
        print(to_mermaid(plan))
    else:
        print(f"# {plan.goal}\n")
        for task in plan.tasks:
            deps = ", ".join(task.dependencies) or "none"
            print(f"## {task.id}: {task.title} ({task.priority})")
            print(task.objective)
            print(f"Dependencies: {deps}")
            if task.days is not None:
                print(f"Estimate: {task.days:g} days")
            print(f"Validation: {task.validation}\n")
        print("## Execution order")
        for i, wave in enumerate(execution_waves(plan), 1):
            print(f"{i}. {', '.join(wave)}" + ("  (parallel)" if len(wave) > 1 else ""))
        total = critical_path_days(plan)
        length = f" ({total:g} days)" if total is not None else ""
        print(f"\nCritical path{length}: {' -> '.join(critical_path(plan))}\n")
        print("## Risks")
        for risk in plan.risks:
            print(f"- {risk}")


if __name__ == "__main__":
    main()
