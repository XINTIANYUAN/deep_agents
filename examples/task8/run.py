"""Run the small, auditable AAPL research project against a local model."""

import argparse
from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import shutil
from threading import Lock
from uuid import uuid4

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tracers.langchain import wait_for_all_tracers
from langchain_core.utils.uuid import uuid7
from langchain_openai import ChatOpenAI
from langsmith import tracing_context

from data_engine import acquire, calculate, digest
from report_view import render
from research_gate import ResearchGate, analysis_issues, has_trade_instruction


def write_permissions(path):
    return [FilesystemPermission(operations=["write"], paths=[path], mode="allow"),
            FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")]


def run(output: Path, data_mode: str):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    data, provenance = acquire(data_mode, output / "raw-sources")
    metrics = calculate(data)
    workspace = output / "workspace"
    for name in ["inputs", "notes", "outputs"]:
        (workspace / name).mkdir(parents=True, exist_ok=True)
    shutil.copytree(Path(__file__).parent / "skills", workspace / "skills")
    evidence = {"symbol": data["symbol"], "data_mode": data_mode, "fetched_at": data["fetched_at"],
                "price_metrics": metrics, "financials": data["financials"], "sources": data["sources"],
                "limits": ["固定 FY2026 Q4 官方材料，不自动发现最新财报。", "未提供估值、资产负债表、同行数据；不可编造。"]}
    evidence_path = workspace / "inputs/evidence.json"
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
    original_hash = digest(evidence_path.read_bytes())
    events, tool_names, timeline = [], {}, []
    lock = Lock()

    def event(value):
        with lock:
            events.append(value)
            with (output / "events.jsonl").open("a") as f:
                f.write(json.dumps(value, ensure_ascii=False) + "\n")

    class Observe(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, **kwargs):
            system = "\n".join(m.text for m in messages[0] if m.type == "system")
            all_text = "\n".join(m.text for m in messages[0])
            event({"type": "model", "role": (kwargs.get("metadata") or {}).get("lc_agent_name", "main"),
                   "skill_metadata_visible": "stock-review" in system,
                   "skill_body_in_system": "TASK8_STOCK_REVIEW_BODY" in system,
                   "skill_body_in_context": "TASK8_STOCK_REVIEW_BODY" in all_text,
                   "rules_in_context": "TASK8_STOCK_RULES" in all_text})

        def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):
            name = serialized.get("name", "unknown")
            tool_names[str(run_id)] = name
            event({"type": "tool_start", "id": str(run_id), "name": name, "input": input_str})
            print("工具 · " + name, flush=True)

        def on_tool_end(self, output_value, *, run_id, **kwargs):
            text = output_value.text if hasattr(output_value, "text") else str(output_value)
            event({"type": "tool_end", "id": str(run_id), "name": tool_names.get(str(run_id)),
                   "status": getattr(output_value, "status", "success"), "text": text[:6000]})

    backend = FilesystemBackend(root_dir=workspace, virtual_mode=True)
    local_model = ChatOpenAI(model=os.getenv("TASK8_MODEL", "qwen3.5:4b"),
                            base_url=os.getenv("TASK8_BASE_URL", "http://127.0.0.1:11434/v1"),
                            api_key=os.getenv("TASK8_API_KEY", "ollama"), temperature=0, timeout=180)
    agent = create_deep_agent(
        model=local_model, name="stock-supervisor", backend=backend,
        middleware=[TodoListMiddleware(), ResearchGate(event)], skills=["/skills/"],
        permissions=write_permissions("/outputs/analysis.md"),
        system_prompt=(
            "你负责 AAPL 中文研究简报。先建立三项待办：核验材料与委派、撰写文字分析、读回验收。"
            "首次清单全部 pending，之后逐项先 in_progress 后 completed，保持名称不变。"
            "首次 pending 后的下一次工具调用必须是 write_todos，把第一项设为 in_progress，才能继续。"
            "读取相关 Skill 与参考规则后，调用 task 委派 stock-analyst。"
            "主 Agent 只能写 /outputs/analysis.md，禁止写研究员笔记。"
            "文字只写定性解释，阿拉伯数字和中文数字都不写，不重复数据表的金额、百分比、日期，不估值或预测。"
            "禁止把未覆盖资料说成未公开；价格样本称所选区间。每次只调用一个工具等结果。"
        ),
        subagents=[{
            "name": "stock-analyst", "description": "分析已提供的股票行情指标与官方财报事实，整理证据、口径和风险笔记。",
            "system_prompt": (
                "你是专项分析员。先 read_file 读取 /inputs/evidence.json，按已提供事实概括经营、价格与口径局限，"
                "指出关税退款对毛利率和 EPS 的影响。不要复制数值，不编造债务、净利率或估值。"
                "不要写金额、百分比、年份，阿拉伯数字和中文数字都不写，不要将数字改写成中文。缺失材料只说本次未覆盖。"
                "把中文笔记用 write_file 写入 /notes/research.md，总计不超过400字。只写此路径，最终简短告知路径。"
            ),
            "tools": [], "permissions": write_permissions("/notes/research.md"),
        }],
    )
    trace_id = uuid7()
    tracing = os.getenv("LANGSMITH_TRACING", "").lower() == "true"
    state = {}
    prompt = (
        "请为 AAPL 生成中文股票研究简报。先写 pending 清单，下一次调用必须 write_todos 把第一项改 in_progress，再逐项推进。"
        "先用 read_file 读 /skills/stock-review/SKILL.md 和其 references/review-rules.md，"
        "再 task 委派 stock-analyst 处理 /inputs/evidence.json 并保存 /notes/research.md。"
        "主 Agent 读取笔记后写 /outputs/analysis.md，内容遵循 Skill。读回自己的分析再完成最后待办。"
        "最终只说明输出位置。"
    )
    try:
        with tracing_context(enabled=tracing, project_name="deepagents-task8", parent=False):
            for state in agent.stream({"messages": [{"role": "user", "content": prompt}]},
                config={"run_id": trace_id, "run_name": "task8-aapl-research", "recursion_limit": 80,
                        "callbacks": [Observe()]}, stream_mode="values"):
                todos = state.get("todos", [])
                if todos and (not timeline or todos != timeline[-1]):
                    timeline.append(deepcopy(todos))
                    print("计划 · " + " / ".join(t["status"] + " " + t["content"] for t in todos), flush=True)
    finally:
        if tracing:
            wait_for_all_tracers()
        (output / "messages.json").write_text(json.dumps([m.model_dump(mode="json") for m in state.get("messages", [])], ensure_ascii=False, indent=2))
        (output / "planning.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2))
        print("LangSmith · " + str(trace_id), flush=True)
    analysis = (workspace / "outputs/analysis.md").read_text()
    render(data, metrics, analysis, data_mode, workspace / "outputs")
    starts = [e for e in events if e["type"] == "tool_start"]
    ends = [e for e in events if e["type"] == "tool_end"]
    models = [e for e in events if e["type"] == "model"]
    plain = re.sub(r"https?://\S+", "", analysis)
    checks = {
        "todos_start_pending": bool(timeline) and all(t["status"] == "pending" for t in timeline[0]),
        "todos_use_in_progress": any(t["status"] == "in_progress" for v in timeline for t in v),
        "todos_finish_completed": len(state.get("todos", [])) == 3 and all(t["status"] == "completed" for t in state["todos"]),
        "each_todo_has_in_progress_before_completion": all(len(v) == 3 for v in timeline) and all(
            "in_progress" in (history := [v[i]["status"] for v in timeline])
            and "completed" in history and history.index("in_progress") < history.index("completed") for i in range(3)),
        "custom_subagent_delegated": any(e["name"] == "task" and "stock-analyst" in e["input"] for e in starts),
        "subagent_writes_shared_note": (workspace / "notes/research.md").is_file(),
        "skill_loaded_progressively": bool(models) and models[0]["skill_metadata_visible"] and not models[0]["skill_body_in_context"] and any(m["skill_body_in_context"] for m in models[1:]),
        "reference_rules_loaded": any(m["rules_in_context"] for m in models),
        "source_input_unchanged": digest(evidence_path.read_bytes()) == original_hash,
        "report_has_three_sections": all("## " + h in analysis for h in ["企业经营观察", "价格与风险", "后续核验"]),
        "analysis_read_back": any(e["name"] == "read_file" and "/outputs/analysis.md" in e["input"] for e in starts),
        "qualitative_analysis_omits_numeric_values": not re.search(r"\d|百分之|[零〇一二两三四五六七八九十百千万亿点]+(?:年|月|日|美元|个百分点)", plain),
        "missing_material_not_called_undisclosed": "未公开" not in analysis,
        "application_text_quality_gate_passed": not analysis_issues(analysis),
        "refund_effect_explained": "关税" in analysis and "退款" in analysis,
        "no_trade_instructions": not has_trade_instruction(analysis),
        "sources_and_html_exported": all((workspace / "outputs" / p).is_file() for p in ["report.md", "evidence.json", "index.html"]),
    }
    result = {"trace_id": str(trace_id), "data": provenance, "metrics": metrics, "financials": data["financials"],
              "sources": data["sources"], "model_calls": dict(Counter(m["role"] for m in models)),
              "tool_counts": dict(Counter(e["name"] for e in starts)), "planning_updates": len(timeline),
              "tool_errors": [e for e in ends if e["status"] == "error"],
              "quality_rejections": [e for e in events if e["type"] == "quality_rejection"], "checks": checks}
    (output / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    assert all(checks.values()), "Acceptance failed; inspect results.json and original analysis before publication"
    return workspace / "outputs"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AAPL 股票研究助手：证据、规划、专项分析与报告。")
    parser.add_argument("--data-mode", choices=["snapshot", "live"], default="snapshot")
    parser.add_argument("--output-dir", type=Path, default=Path(".task8-runs") / uuid4().hex)
    parser.add_argument("--serve", action="store_true", help="完成后在 127.0.0.1:5188 展示报告，Ctrl+C 退出。")
    args = parser.parse_args()
    folder = run(args.output_dir, args.data_mode)
    print("报告：" + str(folder / "index.html"), flush=True)
    if args.serve:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        print("打开 http://127.0.0.1:5188/；Ctrl+C 停止 Task8 报告服务。", flush=True)
        ThreadingHTTPServer(("127.0.0.1", 5188), partial(SimpleHTTPRequestHandler, directory=str(folder))).serve_forever()
