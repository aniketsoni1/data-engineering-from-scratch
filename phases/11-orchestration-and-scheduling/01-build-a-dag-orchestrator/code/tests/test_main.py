"""Orchestrator drills: ordering, retries, skip cascades, crash-resume."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_11_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)


def orch(tmp_path, dag, **kw):
    return main.Orchestrator(dag, tmp_path / "state.json", sleep=lambda s: None, **kw)


def ctx_for(tmp_path):
    return {"workdir": tmp_path / "task_io"}


def test_happy_path_runs_everything_in_dependency_order(tmp_path):
    dag = main.build_example_dag()
    order = dag.validate()
    assert order.index("extract") < order.index("transform") < order.index("load")
    assert order.index("validate") < order.index("load")
    runs = orch(tmp_path, dag).run(context=ctx_for(tmp_path))
    assert all(r.state == main.SUCCESS for r in runs.values())
    assert runs["report"].metrics == {"report": "total=110"}


def test_unknown_dependency_and_cycle_fail_at_validation():
    dag = main.Dag("bad")
    dag.task("a", deps=("ghost",))(lambda ctx: {})
    with pytest.raises(ValueError, match="unknown task"):
        dag.validate()

    dag2 = main.Dag("cyclic")
    dag2.task("a", deps=("b",))(lambda ctx: {})
    dag2.task("b", deps=("a",))(lambda ctx: {})
    with pytest.raises(ValueError, match="cycle detected"):
        dag2.validate()


def test_failing_task_exhausts_retry_budget(tmp_path):
    dag = main.build_example_dag(fail_transform=True)
    runs = orch(tmp_path, dag).run(context=ctx_for(tmp_path))
    assert runs["transform"].state == main.FAILED
    assert runs["transform"].attempts == 3  # 1 try + 2 retries
    assert "simulated transform bug" in runs["transform"].error


def test_failure_skips_descendants_but_not_siblings(tmp_path):
    dag = main.build_example_dag(fail_transform=True)
    runs = orch(tmp_path, dag).run(context=ctx_for(tmp_path))
    assert runs["load"].state == main.SKIPPED  # downstream of failure
    assert runs["report"].state == main.SKIPPED  # transitively skipped
    assert runs["validate"].state == main.SUCCESS  # sibling branch unaffected
    assert runs["cleanup"].state == main.SUCCESS  # independent branch runs


def test_state_file_written_after_every_task(tmp_path):
    dag = main.build_example_dag(fail_transform=True)
    orch(tmp_path, dag).run(context=ctx_for(tmp_path))
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert state["dag"] == "mini-elt"
    assert set(state["tasks"]) == set(dag.tasks)
    assert state["tasks"]["transform"]["state"] == main.FAILED


def test_resume_reruns_only_the_failed_and_skipped_tail(tmp_path):
    # Run 1: transform fails; its outputs never land, load/report skipped.
    bad = main.build_example_dag(fail_transform=True)
    orch(tmp_path, bad).run(context=ctx_for(tmp_path))

    # Fix deployed. Resume in a NEW orchestrator (new process, same disk):
    # successes must not re-execute; the tail reads upstream outputs from disk.
    executed: list[str] = []
    good = main.Dag("mini-elt")
    for name, t in main.build_example_dag().tasks.items():

        def wrap(fn, name=name):
            def inner(ctx):
                executed.append(name)
                return fn(ctx)

            return inner

        good.task(name, deps=t.deps, retries=t.retries)(wrap(t.fn))

    runs = orch(tmp_path, good).run(context=ctx_for(tmp_path), resume=True)
    assert all(r.state == main.SUCCESS for r in runs.values())
    assert runs["report"].metrics == {"report": "total=110"}
    assert "extract" not in executed and "validate" not in executed
    assert executed == ["transform", "load", "report"]


def test_resume_depends_on_storage_not_memory(tmp_path):
    """Negative proof of the storage rule: delete extract's output and the
    resumed transform fails — upstream state lives on disk, not in ctx."""
    bad = main.build_example_dag(fail_transform=True)
    orch(tmp_path, bad).run(context=ctx_for(tmp_path))

    (tmp_path / "task_io" / "extract.json").unlink()  # sabotage the storage
    fixed = main.build_example_dag()
    runs = orch(tmp_path, fixed).run(context=ctx_for(tmp_path), resume=True)
    assert runs["transform"].state == main.FAILED
    assert "FileNotFoundError" in runs["transform"].error
    assert runs["load"].state == main.SKIPPED
