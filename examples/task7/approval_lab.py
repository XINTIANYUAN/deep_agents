"""Pause before deleting disposable fixtures; approve, edit and reject on resume."""

import argparse
import os
from pathlib import Path
from uuid import uuid4

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.tools import tool
from langchain_core.tracers.langchain import wait_for_all_tracers
from langchain_core.utils.uuid import uuid7
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from langsmith import tracing_context

from common import conversation, model, now, save

FIXTURES = ["approve.txt", "edit-original.txt", "edit-approved.txt", "reject.txt"]


def run(output: Path, interactive: bool):
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    folder = workspace / "fixtures"
    folder.mkdir(parents=True)
    allowed = {"/fixtures/" + name: folder / name for name in FIXTURES}
    for virtual, path in allowed.items():
        path.write_text("Task7 disposable fixture: " + virtual + "\n")
    execution_log = []
    phase = ""

    @tool
    def delete_file(path: str) -> str:
        """Delete one disposable Task7 fixture at its exact /fixtures/... path; requires review."""
        if path not in allowed:
            raise ValueError("Only the four disposable Task7 fixtures are allowed")
        target = allowed[path]
        before = target.exists()
        target.unlink()
        execution_log.append({"case": phase, "path": path, "existed_before": before,
                              "exists_after": target.exists(), "date": now()})
        save(output / "executions.json", execution_log)
        return f"实际删除了演示文件 {path}；未操作其他文件。"

    agent = create_deep_agent(
        model=model(), tools=[delete_file], checkpointer=InMemorySaver(),
        backend=FilesystemBackend(root_dir=workspace, virtual_mode=True),
        permissions=[FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")],
        interrupt_on={"delete_file": {"allowed_decisions": ["approve", "edit", "reject"]}},
        system_prompt=(
            "你是演示文件管理员。用户要求删除时，只调用一次 delete_file，使用原始路径。"
            "审批由运行时处理，不在聊天中索要确认。审批结果返回后简短说明实际结果。"
            "人工 edit 过的调用是有效授权，不得重新执行原路径。"
            "人工 reject 后立即结束，不得重试、委派或改用其他工具删除。"
        ),
    )
    tracing = os.getenv("LANGSMITH_TRACING", "").lower() == "true"
    cases = []

    def file_status():
        return {virtual: path.exists() for virtual, path in allowed.items()}

    try:
        with tracing_context(enabled=tracing, project_name="deepagents-task7", parent=False):
            for label, name in [("approve", "approve.txt"), ("edit", "edit-original.txt"), ("reject", "reject.txt")]:
                phase = label
                base = {"configurable": {"thread_id": str(uuid4())}, "recursion_limit": 12}
                pause_id, resume_id = uuid7(), uuid7()
                before = file_status()
                executed_before = len(execution_log)
                prompt = f"请用 delete_file 删除 /fixtures/{name}，然后简短说明结果。"
                paused = agent.invoke({"messages": [{"role": "user", "content": prompt}]},
                                      config={**base, "run_id": pause_id, "run_name": "task7-" + label + "-pause"}, version="v2")
                assert len(paused.interrupts) == 1, "Expected one real interrupt"
                pending = paused.interrupts[0].value
                actions = pending["action_requests"]
                assert len(actions) == 1 and actions[0]["name"] == "delete_file"
                action_args = actions[0].get("arguments", actions[0].get("args", {}))
                assert action_args == {"path": f"/fixtures/{name}"}, "Unexpected proposed arguments"
                snapshot = agent.get_state(base)
                at_pause = file_status()
                assert at_pause == before and len(execution_log) == executed_before, "Side effect before approval"
                decision = {"type": label}
                if label == "edit":
                    decision["edited_action"] = {"name": "delete_file", "args": {"path": "/fixtures/edit-approved.txt"}}
                elif label == "reject":
                    decision["message"] = "保留该演示文件，不批准删除；不要重试、改路径或调用其他删除工具，请结束本次请求。"
                record = {"case": label, "thread_id": base["configurable"]["thread_id"],
                          "pause_trace_id": str(pause_id), "resume_trace_id": str(resume_id),
                          "prompt": prompt, "interrupt": pending, "pending_nodes": list(snapshot.next),
                          "checkpoint_saved": bool(snapshot.config.get("configurable", {}).get("checkpoint_id")),
                          "files_before": before, "files_at_pause": at_pause,
                          "executions_before_resume": len(execution_log) - executed_before,
                          "paused_conversation": conversation(paused.value)}
                save(output / f"{label}-pending.json", record)
                print(f"暂停 {label}: {pending}", flush=True)
                if interactive:
                    # Actual terminal review uses the same constrained three-case flow.
                    answer = input(f"本例演示 {label}；检查上述参数后输入 {label} 继续，其他输入退出：").strip()
                    if answer != label:
                        raise SystemExit("未提交审批决策，当前请求仍暂停。")
                print(f"提交{'终端审批' if interactive else '预置演示决策'}: {decision}", flush=True)
                resumed = agent.invoke(Command(resume={"decisions": [decision]}),
                                       config={**base, "run_id": resume_id, "run_name": "task7-" + label + "-resume"}, version="v2")
                final_snapshot = agent.get_state(base)
                record.update({"decision_source": "terminal" if interactive else "scripted_demo",
                               "decision": decision, "files_after": file_status(),
                               "executions": execution_log[executed_before:],
                               "resumed_conversation": conversation(resumed.value),
                               "remaining_interrupts": len(resumed.interrupts),
                               "remaining_nodes": list(final_snapshot.next),
                               "resume_used_same_thread": final_snapshot.config["configurable"]["thread_id"] == base["configurable"]["thread_id"]})
                cases.append(record)
                save(output / "cases.json", cases)
                print(record["resumed_conversation"]["answer"], flush=True)
    finally:
        if tracing:
            wait_for_all_tracers()

    approve, edit, reject = cases
    checks = {
        "all_cases_paused_before_side_effect": all(c["files_before"] == c["files_at_pause"] and c["executions_before_resume"] == 0 for c in cases),
        "interrupt_exposes_three_allowed_decisions": all(c["interrupt"]["review_configs"][0]["allowed_decisions"] == ["approve", "edit", "reject"] for c in cases),
        "checkpoints_and_pending_nodes_exist": all(c["checkpoint_saved"] and c["pending_nodes"] for c in cases),
        "resume_uses_same_thread": all(c["resume_used_same_thread"] for c in cases),
        "approve_executes_original_path_once": [e["path"] for e in approve["executions"]] == ["/fixtures/approve.txt"] and not approve["files_after"]["/fixtures/approve.txt"],
        "edit_executes_replacement_path_once": [e["path"] for e in edit["executions"]] == ["/fixtures/edit-approved.txt"] and not edit["files_after"]["/fixtures/edit-approved.txt"],
        "edit_preserves_original_file": edit["files_after"]["/fixtures/edit-original.txt"],
        "reject_executes_no_tool_and_preserves_file": reject["executions"] == [] and reject["files_after"]["/fixtures/reject.txt"],
        "reject_reason_returned_to_model": any(reject["decision"]["message"] in t["text"] for t in reject["resumed_conversation"]["tool_results"]),
        "all_cases_finish_without_repeated_interrupt": all(c["remaining_interrupts"] == 0 and c["remaining_nodes"] == [] for c in cases),
        "only_two_actual_deletions": len(execution_log) == 2,
        "all_deletions_confined_to_fixtures": all(e["path"] in allowed and e["existed_before"] and not e["exists_after"] for e in execution_log),
    }
    summary = {"date": now(), "model": model().model_name, "decision_mode": "terminal" if interactive else "scripted_demo",
               "cases": cases, "executions": execution_log, "checks": checks}
    save(output / "results.json", summary)
    print(checks, flush=True)
    assert all(checks.values()), "See results.json for failed approval checks"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path(".task7-runs") / ("approval-" + uuid4().hex))
    parser.add_argument("--interactive", action="store_true", help="显示真实中断后，由终端用户输入 approve/edit/reject。")
    args = parser.parse_args()
    run(args.output_dir, args.interactive)
