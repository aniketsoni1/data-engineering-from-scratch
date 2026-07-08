"""A DAG orchestrator from scratch: deps, retries, state, resume.

Airflow/Dagster/Prefect distilled to their load-bearing walls:

* a **task registry** with dependencies (the DAG)
* **topological execution** — dependencies before dependents
* **retry budgets** per task with injected sleep (testable backoff)
* **failure isolation** — a failed task SKIPS its descendants, but
  unrelated branches keep running (partial progress beats no progress)
* a **state file** after every task — a crashed run RESUMES, re-running
  only what didn't succeed (which is safe because tasks are idempotent —
  phase 05 is a prerequisite of this lesson for a reason)

Task functions receive a context dict and return a metrics dict.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TaskFn = Callable[[dict[str, Any]], dict[str, Any]]

#: Terminal task states. PENDING/RUNNING never persist to the state file.
SUCCESS, FAILED, SKIPPED = "success", "failed", "skipped"


@dataclass
class Task:
    name: str
    fn: TaskFn
    deps: tuple[str, ...] = ()
    retries: int = 0  # retries AFTER the first attempt
    retry_delay: float = 0.1


@dataclass
class TaskRun:
    state: str
    attempts: int = 0
    metrics: dict[str, Any] = field(default_factory=dict)
    error: str = ""


class Dag:
    """Task registry + validation. Fails loudly on unknown deps and cycles."""

    def __init__(self, name: str):
        self.name = name
        self.tasks: dict[str, Task] = {}

    def task(
        self, name: str, deps: tuple[str, ...] = (), retries: int = 0, retry_delay: float = 0.1
    ) -> Callable[[TaskFn], TaskFn]:
        """Decorator registration: @dag.task("silver", deps=("bronze",))."""

        def register(fn: TaskFn) -> TaskFn:
            if name in self.tasks:
                raise ValueError(f"duplicate task name: {name!r}")
            self.tasks[name] = Task(name, fn, deps, retries, retry_delay)
            return fn

        return register

    def validate(self) -> list[str]:
        """Return topological order; raise on unknown deps or cycles."""
        for t in self.tasks.values():
            unknown = [d for d in t.deps if d not in self.tasks]
            if unknown:
                raise ValueError(f"task {t.name!r} depends on unknown task(s): {unknown}")
        remaining = {n: set(t.deps) for n, t in self.tasks.items()}
        order: list[str] = []
        while remaining:
            ready = sorted(n for n, deps in remaining.items() if not deps)
            if not ready:
                raise ValueError(f"cycle detected among tasks: {sorted(remaining)}")
            order.extend(ready)
            for n in ready:
                del remaining[n]
            for deps in remaining.values():
                deps.difference_update(ready)
        return order


class Orchestrator:
    """Executes a Dag with retries, downstream skipping, and resumable state."""

    def __init__(self, dag: Dag, state_path: Path, sleep: Callable[[float], None] = time.sleep):
        self.dag = dag
        self.state_path = state_path
        self.sleep = sleep
        self.runs: dict[str, TaskRun] = {}

    # ---- state persistence ---------------------------------------------
    def _load_state(self) -> None:
        if self.state_path.is_file():
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
            self.runs = {k: TaskRun(**v) for k, v in raw["tasks"].items()}

    def _save_state(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"dag": self.dag.name, "tasks": {k: vars(v) for k, v in self.runs.items()}}
        self.state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # ---- execution --------------------------------------------------------
    def _execute_with_retries(self, task: Task, context: dict[str, Any]) -> TaskRun:
        run = TaskRun(state=FAILED)
        for attempt in range(1, task.retries + 2):
            run.attempts = attempt
            try:
                run.metrics = task.fn(context)
                run.state = SUCCESS
                run.error = ""
                return run
            except Exception as exc:
                run.error = f"{type(exc).__name__}: {exc}"
                if attempt <= task.retries:
                    self.sleep(task.retry_delay)
        return run

    def run(
        self, context: dict[str, Any] | None = None, resume: bool = False
    ) -> dict[str, TaskRun]:
        """Run the whole DAG. With resume=True, prior successes are kept."""
        context = context or {}
        order = self.dag.validate()
        if resume:
            self._load_state()
        else:
            self.runs = {}

        for name in order:
            task = self.dag.tasks[name]
            if resume and self.runs.get(name, TaskRun("")).state == SUCCESS:
                continue  # already done in a previous run — idempotency makes this safe
            dep_states = [self.runs[d].state for d in task.deps]
            if any(s in (FAILED, SKIPPED) for s in dep_states):
                self.runs[name] = TaskRun(state=SKIPPED, error="upstream failed or skipped")
            else:
                self.runs[name] = self._execute_with_retries(task, context)
            self._save_state()  # after EVERY task: crash = resume point
        return self.runs


# --------------------------------------------------------------------------
# A worked example DAG: mini ELT with a diamond dependency + independent branch.
#   extract ─→ transform ─→ load ─→ report
#      └────→ validate ────┘
#   cleanup (independent branch, always runs)
#
# Design rule that makes RESUME sound: tasks communicate through STORAGE
# (files under ctx["workdir"]), never through in-process memory. A resumed
# run is a new process — anything a downstream task needs must already be
# on disk, written by an (idempotent) upstream task in some earlier run.
# --------------------------------------------------------------------------
def build_example_dag(fail_transform: bool = False) -> Dag:
    dag = Dag("mini-elt")

    def _read(ctx, name: str) -> Any:
        return json.loads((ctx["workdir"] / name).read_text(encoding="utf-8"))

    def _write(ctx, name: str, payload: Any) -> None:
        ctx["workdir"].mkdir(parents=True, exist_ok=True)
        (ctx["workdir"] / name).write_text(json.dumps(payload), encoding="utf-8")

    @dag.task("extract")
    def extract(ctx):
        rows = list(range(1, 11))
        _write(ctx, "extract.json", rows)
        return {"extracted": len(rows)}

    @dag.task("validate", deps=("extract",))
    def validate(ctx):
        rows = _read(ctx, "extract.json")
        assert all(isinstance(r, int) for r in rows)
        return {"validated": len(rows)}

    @dag.task("transform", deps=("extract",), retries=2, retry_delay=0.05)
    def transform(ctx):
        if fail_transform:
            raise RuntimeError("simulated transform bug")
        doubled = [r * 2 for r in _read(ctx, "extract.json")]
        _write(ctx, "transform.json", doubled)
        return {"transformed": len(doubled)}

    @dag.task("load", deps=("transform", "validate"))
    def load(ctx):
        total = sum(_read(ctx, "transform.json"))
        _write(ctx, "load.json", {"total": total})
        return {"loaded_total": total}

    @dag.task("report", deps=("load",))
    def report(ctx):
        return {"report": f"total={_read(ctx, 'load.json')['total']}"}

    @dag.task("cleanup")
    def cleanup(ctx):
        return {"cleaned": True}

    return dag


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, default=Path(__file__).parent / "_workdir" / "state.json"
    )
    parser.add_argument("--fail-transform", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    dag = build_example_dag(fail_transform=args.fail_transform)
    context = {"workdir": args.state.parent / "task_io"}
    runs = Orchestrator(dag, args.state).run(context=context, resume=args.resume)
    for name in dag.validate():
        r = runs[name]
        print(f"{r.state:<8} {name:<10} attempts={r.attempts} {r.metrics or r.error}")
    return 0 if all(r.state == SUCCESS for r in runs.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
