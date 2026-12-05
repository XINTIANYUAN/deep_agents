# DeepAgents 研究助手

这是用 AgentSeek 的 `deepagents/research` 模板搭建的 Task1 项目。后端运行 DeepAgents 研究图，网页展示待办、Tavily 搜索和带引用的 Markdown 报告。

**结营入口：[Task1–Task8 中文结营总结](docs/graduation-summary.md)**，集中查看完成情况、验收结果、踩坑心得与 Task8 项目演示。

## Task1 学习资料

| 文档 | 内容 |
| --- | --- |
| [学习笔记](docs/task1/learning-notes.md) | 环境配置、操作步骤、踩坑排查和实测记录 |
| [学习心得](docs/task1/learning-reflections.md) | 从实操中学到的排查、验收和 Trace 分析方法 |
| [课程反馈](docs/task1/course-feedback.md) | 结合实测给课程材料的改进建议 |

## Task2 第一个 Deep Agent

| 入口 | 内容 |
| --- | --- |
| [可运行示例](examples/task2/agent.py) | 用本地模型调用模拟天气和计算器工具 |
| [学习笔记](docs/task2/learning-notes.md) | 运行命令、排查过程、验收记录和 LangSmith 截图 |
| [学习心得](docs/task2/learning-reflections.md) | 三层架构、工具参数和调用链的实操体会 |
| [课程反馈](docs/task2/course-feedback.md) | 对第 1、2 章的改进建议 |

## Task3 虚拟文件系统

| 入口 | 内容 |
| --- | --- |
| [可运行实验](examples/task3/filesystem_lab.py) | 文件读写与搜索、大结果自动卸载、三种 Backend 对比 |
| [学习笔记](docs/task3/learning-notes.md) | 复现命令、实测记录、Trace 截图和存储对比结论 |
| [学习心得](docs/task3/learning-reflections.md) | 按需取用上下文与文件生命周期的实操体会 |
| [课程反馈](docs/task3/course-feedback.md) | 对第 3 章实验设计与验收方式的建议 |

## Task4 任务规划与分解

| 入口 | 内容 |
| --- | --- |
| [可运行研究 Agent](examples/task4/research_agent.py) | 显式启用待办规划，检索三大 Harness 并写报告 |
| [学习笔记](docs/task4/learning-notes.md) | 状态流转、复现命令、实测记录和问题复盘 |
| [学习心得](docs/task4/learning-reflections.md) | 把清单、实际工具和报告放在一起验收 |
| [课程反馈](docs/task4/course-feedback.md) | 对第 4 章示例与验收流程的建议 |
| [研究报告](docs/task4/research-report.md) | 基于官方文档的三大 Harness 简要对比 |

## Task5 子 Agent 与上下文隔离

| 入口 | 内容 |
| --- | --- |
| [可运行协作示例](examples/task5/subagent_pipeline.py) | 研究员收集分析、写手成文、主 Agent 验收 |
| [学习笔记](docs/task5/learning-notes.md) | 角色设计、复现命令、隔离检测与实测记录 |
| [学习心得](docs/task5/learning-reflections.md) | 委派、共享文件和产物复核的体会 |
| [课程反馈](docs/task5/course-feedback.md) | 对第 5 章示例和验收方式的建议 |
| [流水线报告](docs/task5/pipeline-report.md) | 上下文隔离与共享文件的中文复核稿 |

## Task6 异步子 Agent 与 Skills

| 入口 | 内容 |
| --- | --- |
| [异步生命周期代码](examples/task6/run_lifecycle.py) | 独立 Agent Server 上启动、追加、并行、查询、取消与续跑 |
| [Skills 演示代码](examples/task6/skills_demo.py) | 从描述发现技能，读取正文与参考规则，再写入验收说明 |
| [SKILL.md](examples/task6/skills/lifecycle-review/SKILL.md) | 可复用的异步生命周期验收能力包 |
| [学习笔记](docs/task6/learning-notes.md) | 环境、运行命令、踩坑、验收日志与逐轮披露记录 |
| [学习心得](docs/task6/learning-reflections.md) | 调度、任务标识、取消与按需加载的体会 |
| [课程反馈](docs/task6/course-feedback.md) | 对第 6、7 章复现和验收方式的建议 |
| [实验记录](docs/task6/experiment-results.json) | 生命周期与 Skills 的实测检查结果 |

## Task7 长期记忆与人工审批

| 入口 | 内容 |
| --- | --- |
| [跨线程记忆实验](examples/task7/memory_lab.py) | CompositeBackend、Store、用户 namespace 与新线程记忆加载 |
| [人工审批实验](examples/task7/approval_lab.py) | 真实暂停后批准、修改参数、拒绝；支持终端交互 |
| [学习笔记](docs/task7/learning-notes.md) | 运行方法、记忆说明、审批过程和踩坑复盘 |
| [学习心得](docs/task7/learning-reflections.md) | 记忆取证、存储边界与审批执行的体会 |
| [课程反馈](docs/task7/course-feedback.md) | 对第 8、9 章实验和验收设计的建议 |
| [验收日志](docs/task7/acceptance-log.md) | 两轮对话、隔离对照及三种审批决策的实测记录 |
| [实验结果](docs/task7/experiment-results.json) | 记忆、审批和 Trace 核对的结构化结论 |

## Task8 综合项目：股票研究助手

| 入口 | 内容 |
| --- | --- |
| [项目 README 与运行方法](examples/task8/README.md) | AAPL 研究流程、数据模式、输出和能力组合 |
| [学习笔记](docs/task8/learning-notes.md) | 操作步骤、数据口径、踩坑与实测验收 |
| [学习心得](docs/task8/learning-reflections.md) | 从课程机制走向完整项目的体会 |
| [课程反馈](docs/task8/course-feedback.md) | 对综合项目与加餐内容的建议 |
| [结营 Demo](docs/task8/demo.md) | 演示步骤、截图和验收入口 |
| [实测报告](docs/task8/research-report.md) | 确定性指标表与 Agent 原始文字分析 |

## 本地运行

先按[学习笔记](docs/task1/learning-notes.md)配置 Python、Node.js、uv 和 `.env`。然后在项目根目录执行：

```sh
uvx agentseek==0.1.6 task sync
uvx agentseek==0.1.6 task frontend
uvx agentseek==0.1.6 doctor
uvx agentseek==0.1.6 dev
```

另开终端运行 `uvx agentseek==0.1.6 doctor --live`，确认前后端端口可达，再打开[本地研究助手](http://127.0.0.1:5174/)。如需使用 Ollama，可照学习笔记里的本地模型启动命令操作。

[课程模板参考](docs/reference/agentseek-course-template.md)记录上游模板的依赖锁定、计划测试和研究产物检查方法。
