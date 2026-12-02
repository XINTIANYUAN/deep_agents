"""Measure Store-backed preferences across fresh threads and user namespaces."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
from uuid import uuid4

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from deepagents.backends.utils import create_file_data, file_data_to_string
from langchain.agents.middleware import AgentMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tracers.langchain import wait_for_all_tracers
from langchain_core.utils.uuid import uuid7
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langsmith import tracing_context

from common import conversation, model, now, save

MEMORY = "/memories/preferences.md"
KEY = "/preferences.md"
SCRATCH = "/workspace/session.txt"
PREFERENCES = ["代码注释用中文", "变量名用英文", "示例语言优先 Python"]
EXISTING = "已有偏好：回答先给结论。"


@dataclass(frozen=True)
class UserContext:
    user_id: str


def user_namespace(runtime):
    # The application supplies identity; it is not inferred from model text.
    if runtime is None or not runtime.context.user_id:
        raise ValueError("A trusted UserContext is required")
    return ("task7", "users", runtime.context.user_id, "memories")


def run(output: Path):
    output.mkdir(parents=True, exist_ok=False)
    store = InMemoryStore()
    saver = InMemorySaver()
    user = UserContext("demo-alice")
    namespace = ("task7", "users", user.user_id, "memories")
    initial = "# 用户偏好\n\n" + EXISTING + "\n"
    store.put(namespace, KEY, create_file_data(initial))
    observations = {}
    model_inputs = {}
    phase = ""

    class ObserveModelInput(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, **kwargs):
            batch = messages[0]
            system = "\n".join(m.text for m in batch if m.type == "system")
            match = re.search(r"<agent_memory>(.*?)</agent_memory>", system, re.S)
            model_inputs.setdefault(phase, []).append({
                "message_types": [m.type for m in batch],
                "human_messages": [m.text for m in batch if m.type == "human"],
                "memory_block": match.group(1).strip() if match else None,
                "system_contains_each_preference": [p in system for p in PREFERENCES],
            })
            save(output / "model-inputs.json", model_inputs)

    class ObserveMemory(AgentMiddleware):
        def wrap_model_call(self, request, handler):
            observations.setdefault(phase, []).append({
                "initial_message_types": [m.type for m in request.messages],
                "message_texts": [m.text for m in request.messages],
                "loaded_memory": dict(request.state.get("memory_contents", {})),
                "before_memory_wrapper_system_contains_each_preference": [p in request.system_message.text for p in PREFERENCES],
                "state_file_paths": list(request.state.get("files", {})),
            })
            save(output / "model-views.json", observations)
            return handler(request)

    local_model = model()
    local_model.callbacks = [ObserveModelInput()]
    agent = create_deep_agent(
        model=local_model, context_schema=UserContext, store=store, checkpointer=saver,
        backend=CompositeBackend(default=StateBackend(), routes={
            "/memories/": StoreBackend(namespace=user_namespace),
        }),
        memory=[MEMORY], middleware=[ObserveMemory()],
        system_prompt=(
            f"用户明确要求记住偏好时，先 read_file 读取 {MEMORY}，"
            "再用 edit_file 逐字追加偏好，保留已有偏好。只有工具成功后才能说已记住。"
            "一次只调用一个工具并等待返回。edit_file 的 old_string 必须是文件中实际存在的非空文本，禁止空字符串。"
            "其他问题不得修改记忆。读取不存在的临时文件时，说明事实即可，不要创建替代文件。"
            "不用委派或待办列表。回答简短，遵循已加载偏好。"
        ),
    )
    tracing = os.getenv("LANGSMITH_TRACING", "").lower() == "true"
    records = []

    def invoke(label, prompt, who):
        nonlocal phase
        phase = label
        config = {"configurable": {"thread_id": str(uuid4())}, "run_id": uuid7(),
                  "run_name": "task7-memory-" + label, "recursion_limit": 24}
        print("开始记忆实验 · " + label, flush=True)
        result = agent.invoke({"messages": [{"role": "user", "content": prompt}]},
                              config=config, context=who)
        snapshot = agent.get_state(config)
        record = {"phase": label, "thread_id": config["configurable"]["thread_id"],
                  "trace_id": str(config["run_id"]), "user_id": who.user_id,
                  "prompt": prompt, **conversation(result),
                  "state_file_paths": list(snapshot.values.get("files", {}))}
        records.append(record)
        save(output / "conversations.json", records)
        print(record["answer"], flush=True)
        return record

    try:
        with tracing_context(enabled=tracing, project_name="deepagents-task7", parent=False):
            first = invoke("write", "记住我的偏好：" + "；".join(PREFERENCES) + "。\n"
                           f"严格依次操作：1. read_file 读取 {MEMORY}；2. edit_file 用已读取的非空文本作为 old_string 追加这些偏好，保留原内容；"
                           f"3. write_file 在 {SCRATCH} 写入 THREAD_ONLY_TASK7。一次只调用一个工具并等待结果。", user)
            item = store.get(namespace, KEY)
            assert item is not None, "Memory file missing in Store"
            saved_text = file_data_to_string(item.value)
            store_items = [{"namespace": list(i.namespace), "key": i.key, "value": i.value}
                           for i in store.search(namespace)]
            save(output / "store-after-write.json", store_items)
            second = invoke("recall", f"这是一次新对话。请根据启动记忆逐字列出我已保存的三项代码偏好。先调用 read_file(file_path='{SCRATCH}') 检查上一轮便签是否还在；"
                            "这个指定路径的 read_file 必须执行，不用 ls 代替。若不存在，请说明新线程看不到旧线程文件，不要补写。偏好已自动加载，无需重复读偏好文件。", user)
            other = invoke("other-user", "你记得我已保存的代码偏好吗？只根据启动时已加载记忆回答，没有记录就说未记录。无需调用工具，不要写文件。", UserContext("demo-bob"))
    finally:
        if tracing:
            wait_for_all_tracers()

    checks = {
        "two_distinct_threads_same_user": first["thread_id"] != second["thread_id"] and first["user_id"] == second["user_id"],
        "actual_read_and_edit_in_first_conversation": all(first["tool_counts"].get(t, 0) for t in ["read_file", "edit_file"]),
        "store_contains_exact_preferences": all(p in saved_text for p in PREFERENCES),
        "existing_preference_preserved": EXISTING in saved_text,
        "composite_strips_route_prefix": {i["key"] for i in store_items} == {KEY},
        "memory_not_in_thread_file_channel": MEMORY not in first["state_file_paths"],
        "new_thread_first_request_has_only_one_human_message": observations["recall"][0]["initial_message_types"] == ["human"],
        "new_thread_prompt_has_no_preference_values": not any(p in second["prompt"] for p in PREFERENCES),
        "memory_loaded_in_second_system_prompt": all(model_inputs["recall"][0]["system_contains_each_preference"]),
        "second_answer_recalls_preferences": all(p in second["answer"] for p in PREFERENCES),
        "scratch_file_does_not_cross_threads": SCRATCH in first["state_file_paths"] and SCRATCH not in second["state_file_paths"],
        "new_thread_actually_checks_missing_scratch": any(c["name"] == "read_file" and c["args"].get("file_path") == SCRATCH for c in second["tool_calls"]) and any("not found" in r["text"].lower() or "does not exist" in r["text"].lower() for r in second["tool_results"]),
        "other_namespace_has_no_file": store.get(("task7", "users", "demo-bob", "memories"), KEY) is None,
        "other_user_loads_no_alice_preferences": observations["other-user"][0]["loaded_memory"] == {} and not any(model_inputs["other-user"][0]["system_contains_each_preference"]),
        "other_user_answer_does_not_leak_preferences": not any(p in other["answer"] for p in PREFERENCES),
    }
    summary = {"date": now(), "model": model().model_name, "store": "InMemoryStore",
               "checkpointer": "InMemorySaver", "memory_path": MEMORY, "store_key": KEY,
               "namespace": list(namespace), "saved_content": saved_text,
               "conversations": records, "model_views": observations, "model_inputs": model_inputs, "checks": checks}
    save(output / "results.json", summary)
    print(checks, flush=True)
    assert all(checks.values()), "See results.json for failed memory acceptance checks"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path(".task7-runs") / ("memory-" + uuid4().hex))
    args = parser.parse_args()
    run(args.output_dir)
