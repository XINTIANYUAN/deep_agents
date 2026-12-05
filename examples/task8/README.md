# AAPL 股票研究助手 · Task8

一个可本机运行的中文股票研究项目：获取可追溯的行情与公司披露，程序计算指标，主 Agent 规划并委派专项分析员，最后生成 Markdown、JSON 与可离线查看的报告页面。

首版聚焦 **AAPL / USD**，使用本地 Ollama `qwen3.5:4b`，沿用项目已锁定依赖。不会执行交易。报告覆盖选定价格区间和固定版本的 Apple FY2026 Q4 官方披露，不自动发现最新财报，也不提供完整估值或同行比较。

## 快速运行

在仓库根目录执行，确保 Task1 配置的本地模型接口 `127.0.0.1:11434` 可用：

```sh
export PATH="$HOME/.local/bin:$PATH"
uv sync --frozen --group dev
export NO_PROXY=127.0.0.1,localhost
export no_proxy="$NO_PROXY"
uv run --frozen --env-file .env python examples/task8/run.py \
  --output-dir .task8-runs/my-demo --serve
```

终端会显示工具调用和计划状态。完成后打开 <http://127.0.0.1:5188/>。Ctrl+C 仅停止 Task8 报告服务；Task1 的 2024/5174 端口继续使用原来的服务。

默认 `--data-mode snapshot`，使用仓库中带来源、日期和原始响应 SHA256 的[实测快照](data/aapl-snapshot.json)。这一模式不需要访问行情网站，仍会真实调用本地模型与 Agent 工具。每次换一个新的输出目录，避免覆盖旧证据。

若需重新获取行情及同一版本的官方财务材料：

```sh
uv run --frozen --env-file .env python examples/task8/run.py \
  --data-mode live --output-dir .task8-runs/my-live-run --serve
```

live 依赖外部接口；失败会停止，不会静默改用旧快照。财务适配器固定指向明确版本的披露页，live 不表示“自动发现最新财报”。页面和报告分别标明行情末日、财报期间、披露日、抓取日。

需要 LangSmith 时在命令前加 `LANGSMITH_TRACING=true`，凭据沿用本地 `.env`，追踪项目为 `deepagents-task8`。可用 `TASK8_MODEL`、`TASK8_BASE_URL`、`TASK8_API_KEY` 覆盖模型配置；不要把真实 Key 写进代码。

## 课程能力怎样串起来

| 能力 | 实际用途 | 验收证据 |
| --- | --- | --- |
| 任务规划 | 显式 TodoListMiddleware，三项清单逐步推进 | planning.json 与终端进度 |
| 子 Agent | stock-analyst 读取证据并写研究笔记 | task 工具、独立模型调用与共享文件 |
| 文件系统 | 原始输入只读，笔记与分析落盘 | inputs、notes、outputs 三层文件 |
| Skills | 按描述发现 stock-review，读取正文和参考规则 | 模型请求中的元数据与后续工具结果 |
| 文件权限加餐 | 主 Agent 只写最终分析，分析员只写笔记 | 真实图上的允许/拒绝写入测试 |
| Streaming 加餐 | values 状态快照与回调显示进度 | 实时终端输出与 events.jsonl |
| 应用级验收闭环 | ResearchGate 拒绝不合格提议，反馈给模型修订 | quality_rejections 与最终检查 |

ResearchGate 是本项目的自定义 Middleware，不是直接启用了课程中的官方 Rubric 中间件。进度展示也使用本机已支持的 `stream_mode="values"`，未声称接入新版 v3 Streaming API。

```mermaid
flowchart LR
    A[行情与官方披露] --> B[日期、币种、数据校验]
    B --> C[Python 计算指标]
    C --> D[主 Agent 列计划与读 Skill]
    D --> E[专项分析员读证据、写笔记]
    E --> F[主 Agent 写分析并读回]
    F --> G[验收规则与文件权限]
    G --> H[HTML / Markdown / JSON]
```

## 数据和数值口径

- 行情：[Yahoo chart](https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=3mo&interval=1d)，非正式接口。只保留纽约日期早于抓取日的日线，避开进行中的当日 K 线。
- 财务：[Apple FY2026 Q4 新闻稿](https://www.apple.com/newsroom/2026/11/apple-reports-fourth-quarter-results/)，截止 2026-09-26、披露于 2026-11-02。金额与增长采用新闻稿的四舍入口径；未导入完整财务报表。
- 区间价格变动、波动率、最大回撤与 MA20 使用 Yahoo 提供的复权收盘价，原始收盘价单独展示。提供者的复权值可能修订。
- 年化波动率 = 日简单收益率的样本标准差 × √252；最大回撤 = 区间价格相对当时历史峰值的最低比率减一。历史区间不是未来收益预测。
- 数值表由代码生成，Agent 仅写定性说明。文字检查用于发现已知错误，不代替逐句事实复核。

## 输出与复现

```text
.task8-runs/<run>/
├── raw-sources/                 # live 模式的原始网络响应
├── workspace/
│   ├── inputs/evidence.json     # 只读指标、事实与来源
│   ├── skills/                 # 本次 Skill 副本
│   ├── notes/research.md        # 子 Agent 的研究笔记
│   └── outputs/
│       ├── analysis.md          # 主 Agent 实际生成的定性分析
│       ├── report.md            # 程序数值表 + Agent 文字
│       ├── evidence.json        # 数据、指标与模式
│       └── index.html           # 自包含报告页面
├── events.jsonl                 # 模型、工具与验收反馈
├── planning.json                # 主 Agent 待办状态
├── messages.json                # 主 Agent 原始消息
└── results.json                 # 实测检查与调用计数
```

输出目录和原始 Trace 不提交到版本库；整理后的报告、验收记录和截图在 [Task8 文档目录](../../docs/task8/)。

```sh
LANGSMITH_TRACING=false uv run --frozen pytest -q
```

测试覆盖独立计算样例、无效/未来数据、纽约当日 K 线排除、官方页面变更时停止、真实文件权限、文字检查和 HTML 转义。图与文件系统测试使用脚本模型控制工具请求，完整 Demo 使用真实本地模型。

## 结营演示

按[演示步骤](../../docs/task8/demo.md)运行，展示规划、子 Agent、文件交接、数据来源、报告与 Trace。阅读[学习笔记](../../docs/task8/learning-notes.md)、[学习心得](../../docs/task8/learning-reflections.md)与[课程反馈](../../docs/task8/course-feedback.md)。
