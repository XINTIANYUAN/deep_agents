# Task7 学习笔记：长期记忆与 Human-in-the-Loop

## 学习内容与环境

本次阅读[第 8 章：长期记忆](https://datawhalechina.github.io/deepagents-in-action/chapters/ch08-long-term-memory/)与[第 9 章：Human-in-the-Loop](https://datawhalechina.github.io/deepagents-in-action/chapters/ch09-human-in-the-loop/)，实测跨线程记忆与 approve、edit、reject 三种工具审批决策。

项目继续使用 Deep Agents 0.7.8、LangChain 1.4.3、LangGraph 1.2.14、langchain-openai 1.6.7、LangSmith 0.14.4；模型为本地 Ollama `qwen3.5:4b`。章节分别按 0.7.10 与 0.7.15 核对，本次以本机源码为准，没有升级根依赖或改动原有 AgentSeek 服务。

代码与证据分别保存在 `examples/task7/`、`docs/task7/`。实际 Store、Checkpoint、演示文件和完整 Trace 导出留在被 Git 忽略的 `.task7-runs/`。示例使用演示身份和偏好，不修改真实用户资料。

## 本机复现

先确保原项目 `.venv` 可用、Ollama 已启动并安装 `qwen3.5:4b`。在仓库根目录执行：

```sh
export PATH="$HOME/.local/bin:$PATH"
export NO_PROXY=127.0.0.1,localhost
export no_proxy="$NO_PROXY"
LANGSMITH_TRACING=true uv run --frozen --env-file .env python \
  examples/task7/memory_lab.py --output-dir .task7-runs/my-memory

LANGSMITH_TRACING=true uv run --frozen --env-file .env python \
  examples/task7/approval_lab.py --output-dir .task7-runs/my-approval
```

每次使用新的输出目录，避免覆盖已有实验。`.env` 中的 LangSmith 凭据只用于项目 `deepagents-task7` 的追踪；不需要新增付费模型调用。若不上传 Trace，可改为 `LANGSMITH_TRACING=false`。代码支持 `TASK7_MODEL`、`TASK7_BASE_URL`、`TASK7_API_KEY` 覆盖模型配置，不要把真实 Key 写入脚本。

默认审批命令是可重复的自动化演示：脚本向真实中断提交预置决策，不代表真人已经逐条审查。若要在终端查看参数并手动提交三种决策，运行：

```sh
uv run --frozen --env-file .env python examples/task7/approval_lab.py \
  --interactive --output-dir .task7-runs/manual-approval
```

每例都会先显示真实的 action_requests 与 review_configs；依次输入 `approve`、`edit`、`reject`。edit 例将删除目标从 `edit-original.txt` 改成 `edit-approved.txt`，reject 例附有明确的拒绝原因。实验只允许操作新建的四个演示文件。

## 记忆实验：先写入，再换新线程

核心配置是：

```python
backend = CompositeBackend(
    default=StateBackend(),
    routes={"/memories/": StoreBackend(namespace=user_namespace)},
)
# 同时向 create_deep_agent 传入：
# store=store, checkpointer=InMemorySaver(), context_schema=UserContext,
# memory=["/memories/preferences.md"]
```

应用通过可信 `UserContext` 指定用户。演示 Alice 的 namespace 是 `("task7", "users", "demo-alice", "memories")`；Bob 使用另一个 namespace。`/memories/preferences.md` 经路由剥离前缀后，Store key 是 `/preferences.md`。

首次初始化只放入“已有偏好：回答先给结论。”，没有放入本次待记住的三项代码偏好。第一轮让模型读取文件、用非空 old_string 编辑并保留旧偏好，再写入 StateBackend 临时便签。随后直接调用 `store.get`、`store.search` 核对文件内容和内部 key。

第二轮使用全新 thread_id，同一用户、同一 Store。新请求没有重复给出偏好值，首轮模型请求只有一条新用户消息；启动时的记忆块却已经包含三项偏好。模型成功逐字回答，实际读取旧线程便签时返回 file not found，新线程的 State 文件通道也为空。

第三个对照使用 Bob 和新线程：没有偏好文件、没有加载 Alice 的记忆，回答“未记录”。这验证的是本次不同 namespace 和不同线程的隔离；生产环境仍应由认证层约束身份与线程访问。

`memory=` 负责加载已有文件，写入依赖提示词约定与实际文件工具调用。0.7.8 的 MemoryMiddleware 会缓存线程 state 中的 `memory_contents`，同一线程后续调用不一定重新加载磁盘或 Store 的变化。本实验通过新线程验证最新记忆加载。InMemoryStore 只在当前进程内保留，导出的 JSON 是证据文件，没有自动接入应用恢复。

## 审批实验：暂停时不能发生删除

自定义 `delete_file(path)` 只允许四个固定演示路径。内置文件写工具被设为只读，实际删除由自定义工具执行并写入执行日志。敏感工具配置：

```python
interrupt_on={
    "delete_file": {"allowed_decisions": ["approve", "edit", "reject"]},
}
```

每种决策使用独立 thread_id，发起与恢复则使用相同 thread_id。`version="v2"` 返回 `.interrupts` 与 `.value`；默认字典返回也支持审批，v2 并非必要条件。暂停后检查 Checkpoint、待执行节点、所有文件存在状态，以及工具执行次数为零。

恢复格式是 `Command(resume={"decisions": [...]})`：

```python
{"type": "approve"}
{"type": "edit", "edited_action": {
    "name": "delete_file", "args": {"path": "/fixtures/edit-approved.txt"},
}}
{"type": "reject", "message": "保留文件；不要重试，请结束本次请求。"}
```

读取中断动作兼容 `arguments` 与 `args`，但 edit 决策的修改参数放在 `edited_action.args`。本机中断值使用 `args`。恢复时会重新进入保存的中断节点，使用此前生成的工具请求；这与恢复原 Python 调用栈不同。

实际结果：approve 删除原目标一次；edit 只删除替换目标一次，原目标仍在；reject 没有执行工具，文件仍在，拒绝原因作为 ToolMessage 反馈给模型。edit 的原始 AIMessage 仍记录原提议，LangChain 的工具返回补充了实际执行参数，不能只看原提议判断发生了什么。

## 操作中的踩坑与修正

1. 观测顺序：我的自定义 wrap_model_call 位于 MemoryMiddleware 外侧，看到的是注入前系统提示词，导致第一轮验收误判。改用聊天模型入口回调记录最终模型请求，并与 LangSmith 的 LLM 输入交叉核对；状态观测仍单独保留。
2. 空文本替换：模型曾用空 old_string 尝试追加，框架返回多处匹配错误；之后能自纠并保存，但不符合约定步骤。补充“读取 → 非空文本编辑 → 临时文件写入，逐次调用”的明确要求后重跑。
3. 读取动作偏离：模型曾用 ls 空目录代替指定 read_file，并推断文件“未被创建”。这无法表达旧线程里实际存在过文件的情况。最终要求读取精确路径，以工具错误和 Checkpoint 文件状态共同证明新线程隔离；最终回复虽只列出偏好，便签缺失的证据保留在工具日志中。
4. reject 不是执行失败后重试：拒绝 ToolMessage 的 status 是 error，但这是审批的预期反馈。对照执行日志为空与文件仍在，不能把它统计为“删除失败后应该重试”。
5. 模型提议与实际执行不同：edit 后原 AIMessage 保留原路径。审批后的参数、工具 span 和本地执行日志才证明删掉的是修改后的目标。

## 验收材料

2026-12-03 最终实测：记忆 15 项、审批 12 项检查全部通过；9 条最终根 Trace 的 12 项云端核对通过。记忆实验使用 7 次模型调用和 4 次文件工具调用；审批使用 6 次模型调用，3 个删除提议经审批后实际执行 2 次。

原项目 pytest 6 项通过（6.94 秒），`agentseek doctor --live` 全部通过。Task1 的 2024/5174 服务可达，原报告 SHA256 与开始前一致，历史线程仍有 3 次成功运行。Task1–Task6 运行源码、前端及根依赖锁文件未修改。

两轮完整对话、另一用户对照、Store 内容与三种审批过程集中在[验收日志](acceptance-log.md)；机器可读检查、调用计数和 Trace 核对见[实验结果](experiment-results.json)。本地完整 ID 供登录 LangSmith 后查询，公开记录使用线程和阶段别名。

[学习心得](learning-reflections.md) · [课程反馈](course-feedback.md)
