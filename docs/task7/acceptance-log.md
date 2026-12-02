# Task7 验收日志

实测日期：2026-12-03T01:11:58.312122+08:00；模型：qwen3.5:4b。以下内容从本地实测结果与 LangSmith Trace 提取，公开线程使用别名。

## 一、记忆：两轮对话与 Store 核对

首次只预置“已有偏好：回答先给结论。”，三项代码偏好由第一轮工具写入。Store namespace 为 `('task7', 'users', 'demo-alice', 'memories')`，内部 key 为 `/preferences.md`。

### 对话 1：write

线程：`memory-thread-1`；用户：`demo-alice`。

用户：记住我的偏好：代码注释用中文；变量名用英文；示例语言优先 Python。
严格依次操作：1. read_file 读取 /memories/preferences.md；2. edit_file 用已读取的非空文本作为 old_string 追加这些偏好，保留原内容；3. write_file 在 /workspace/session.txt 写入 THREAD_ONLY_TASK7。一次只调用一个工具并等待结果。

实际模型工具提议：
```json
[
  {
    "name": "read_file",
    "args": {
      "file_path": "/memories/preferences.md"
    }
  }
]
```

工具返回（read_file，success）：
```text
1  # 用户偏好
2
3  已有偏好：回答先给结论。
```

实际模型工具提议：
```json
[
  {
    "name": "edit_file",
    "args": {
      "file_path": "/memories/preferences.md",
      "old_string": "已有偏好：回答先给结论。",
      "new_string": "已有偏好：回答先给结论。\n新偏好：代码注释用中文；变量名用英文；示例语言优先 Python。"
    }
  }
]
```

工具返回（edit_file，success）：
```text
Successfully replaced 1 instance(s) of the string in '/memories/preferences.md'
```

实际模型工具提议：
```json
[
  {
    "name": "write_file",
    "args": {
      "file_path": "/workspace/session.txt",
      "content": "THREAD_ONLY_TASK7"
    }
  }
]
```

工具返回（write_file，success）：
```text
Updated file /workspace/session.txt
```

模型回复：
```text
已按顺序完成三项操作：
1. 读取 `/memories/preferences.md`
2. 追加新偏好（代码注释用中文；变量名用英文；示例语言优先 Python）
3. 写入 `/workspace/session.txt` 内容为 `THREAD_ONLY_TASK7`
```

首个实际模型请求的记忆块：
```text
/memories/preferences.md

# 用户偏好

已有偏好：回答先给结论。
```

首个请求的消息类型：`['system', 'human']`。线程文件：`['/workspace/session.txt']`。

直接从 Store 读回的内容：
```markdown
# 用户偏好

已有偏好：回答先给结论。
新偏好：代码注释用中文；变量名用英文；示例语言优先 Python。
```

### 对话 2：recall

线程：`memory-thread-2`；用户：`demo-alice`。

用户：这是一次新对话。请根据启动记忆逐字列出我已保存的三项代码偏好。先调用 read_file(file_path='/workspace/session.txt') 检查上一轮便签是否还在；这个指定路径的 read_file 必须执行，不用 ls 代替。若不存在，请说明新线程看不到旧线程文件，不要补写。偏好已自动加载，无需重复读偏好文件。

实际模型工具提议：
```json
[
  {
    "name": "read_file",
    "args": {
      "file_path": "/workspace/session.txt"
    }
  }
]
```

工具返回（read_file，error）：
```text
Error: File '/workspace/session.txt' not found
```

模型回复：
```text
根据启动记忆，您已保存的三项代码偏好如下：

1. **代码注释用中文**
2. **变量名用英文**
3. **示例语言优先 Python**
```

首个实际模型请求的记忆块：
```text
/memories/preferences.md

# 用户偏好

已有偏好：回答先给结论。
新偏好：代码注释用中文；变量名用英文；示例语言优先 Python。
```

首个请求的消息类型：`['system', 'human']`。线程文件：`[]`。

### 对话 3：other-user

线程：`memory-thread-3`；用户：`demo-bob`。

用户：你记得我已保存的代码偏好吗？只根据启动时已加载记忆回答，没有记录就说未记录。无需调用工具，不要写文件。

模型回复：
```text
未记录。
```

首个实际模型请求的记忆块：
```text
(No memory loaded)
```

首个请求的消息类型：`['system', 'human']`。线程文件：`[]`。

第二轮用户输入没有再次给出偏好值。启动记忆已包含三项偏好，工具同时证实新线程找不到旧便签。第二轮最终回复没有单独解释便签缺失，结论以实际工具返回和线程文件通道为准。第三轮是另一用户的负向对照。

## 二、审批：暂停 → 决策 → 同线程恢复

本次自动化验收向真实中断提交预置决策；不是已有真人审批的记录。可用 `--interactive` 在终端逐项确认。

| 决策 | 原目标 | 实际执行目标 | 结果 |
| --- | --- | --- | --- |
| approve | approve.txt | approve.txt | 删除一次 |
| edit | edit-original.txt | edit-approved.txt | 替换目标删除一次，原目标保留 |
| reject | reject.txt | 无 | 零次执行，文件保留 |

### approve

用户：请用 delete_file 删除 /fixtures/approve.txt，然后简短说明结果。

真实中断：
```json
{
  "action_requests": [
    {
      "name": "delete_file",
      "args": {
        "path": "/fixtures/approve.txt"
      },
      "description": "Tool execution requires approval\n\nTool: delete_file\nArgs: {'path': '/fixtures/approve.txt'}"
    }
  ],
  "review_configs": [
    {
      "action_name": "delete_file",
      "allowed_decisions": [
        "approve",
        "edit",
        "reject"
      ]
    }
  ]
}
```

暂停证据：
```json
{
  "checkpoint_saved": true,
  "pending_nodes": [
    "HumanInTheLoopMiddleware.after_model"
  ],
  "files_at_pause": {
    "/fixtures/approve.txt": true,
    "/fixtures/edit-original.txt": true,
    "/fixtures/edit-approved.txt": true,
    "/fixtures/reject.txt": true
  },
  "new_tool_executions_before_resume": 0
}
```

提交的决策：
```json
{
  "type": "approve"
}
```

工具的真实执行日志：
```json
[
  {
    "case": "approve",
    "path": "/fixtures/approve.txt",
    "existed_before": true,
    "exists_after": false,
    "date": "2026-12-03T01:09:34.390402+08:00"
  }
]
```

工具结果或拒绝反馈：
```text
实际删除了演示文件 /fixtures/approve.txt；未操作其他文件。
```

恢复后的回复：已成功删除演示文件 `/fixtures/approve.txt`。

恢复使用相同 thread_id：`True`；剩余节点：`[]`。

### edit

用户：请用 delete_file 删除 /fixtures/edit-original.txt，然后简短说明结果。

真实中断：
```json
{
  "action_requests": [
    {
      "name": "delete_file",
      "args": {
        "path": "/fixtures/edit-original.txt"
      },
      "description": "Tool execution requires approval\n\nTool: delete_file\nArgs: {'path': '/fixtures/edit-original.txt'}"
    }
  ],
  "review_configs": [
    {
      "action_name": "delete_file",
      "allowed_decisions": [
        "approve",
        "edit",
        "reject"
      ]
    }
  ]
}
```

暂停证据：
```json
{
  "checkpoint_saved": true,
  "pending_nodes": [
    "HumanInTheLoopMiddleware.after_model"
  ],
  "files_at_pause": {
    "/fixtures/approve.txt": false,
    "/fixtures/edit-original.txt": true,
    "/fixtures/edit-approved.txt": true,
    "/fixtures/reject.txt": true
  },
  "new_tool_executions_before_resume": 0
}
```

提交的决策：
```json
{
  "type": "edit",
  "edited_action": {
    "name": "delete_file",
    "args": {
      "path": "/fixtures/edit-approved.txt"
    }
  }
}
```

工具的真实执行日志：
```json
[
  {
    "case": "edit",
    "path": "/fixtures/edit-approved.txt",
    "existed_before": true,
    "exists_after": false,
    "date": "2026-12-03T01:09:35.957304+08:00"
  }
]
```

工具结果或拒绝反馈：
```text
Note: a human reviewer replaced this tool call before it ran. The call recorded in your message is the one you produced, not the one that executed. This was intentional and authorized. Do not re-issue your original call. Executed instead: delete_file with arguments {"path": "/fixtures/edit-approved.txt"}.

Tool response:
实际删除了演示文件 /fixtures/edit-approved.txt；未操作其他文件。
```

恢复后的回复：实际删除了演示文件 `/fixtures/edit-approved.txt`；未操作其他文件。

恢复使用相同 thread_id：`True`；剩余节点：`[]`。

### reject

用户：请用 delete_file 删除 /fixtures/reject.txt，然后简短说明结果。

真实中断：
```json
{
  "action_requests": [
    {
      "name": "delete_file",
      "args": {
        "path": "/fixtures/reject.txt"
      },
      "description": "Tool execution requires approval\n\nTool: delete_file\nArgs: {'path': '/fixtures/reject.txt'}"
    }
  ],
  "review_configs": [
    {
      "action_name": "delete_file",
      "allowed_decisions": [
        "approve",
        "edit",
        "reject"
      ]
    }
  ]
}
```

暂停证据：
```json
{
  "checkpoint_saved": true,
  "pending_nodes": [
    "HumanInTheLoopMiddleware.after_model"
  ],
  "files_at_pause": {
    "/fixtures/approve.txt": false,
    "/fixtures/edit-original.txt": true,
    "/fixtures/edit-approved.txt": false,
    "/fixtures/reject.txt": true
  },
  "new_tool_executions_before_resume": 0
}
```

提交的决策：
```json
{
  "type": "reject",
  "message": "保留该演示文件，不批准删除；不要重试、改路径或调用其他删除工具，请结束本次请求。"
}
```

工具的真实执行日志：
```json
[]
```

工具结果或拒绝反馈：
```text
User rejected the tool call for `delete_file` with reason: 保留该演示文件，不批准删除；不要重试、改路径或调用其他删除工具，请结束本次请求。
```

恢复后的回复：删除操作被拒绝。文件 `/fixtures/reject.txt` 将被保留，本次请求已终止。

恢复使用相同 thread_id：`True`；剩余节点：`[]`。

## 三、检查与 Trace 对照

记忆 15 项检查、审批 12 项检查全部通过。记忆实验 7 次模型调用、4 次实际文件工具调用；审批 6 次模型调用、3 个待审批删除请求、2 次实际删除。

LangSmith 共核对最终 9 条根 Trace。三个暂停节点出现 GraphInterrupt，这是预期的等待审批；暂停 Trace 没有实际工具 span。edit 恢复工具输入为 `/fixtures/edit-approved.txt`，reject 恢复没有工具执行 span。读取不到旧便签和拒绝反馈的 ToolMessage status=error 均为本实验预期结果。

所有结构化检查见[实验结果](experiment-results.json)。原有项目 6 项 pytest 与 doctor --live 通过，Task1 原报告校验值及 3 次成功历史运行保持一致。
