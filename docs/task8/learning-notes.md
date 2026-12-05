# Task8 学习笔记：AAPL 股票研究助手

## 项目范围与课程组合

结营项目聚焦 AAPL / USD。输入是带来源与日期的行情、固定版本的官方财务材料；输出是程序指标表、Agent 文字分析、Markdown 和本地报告页。[项目 README](../../examples/task8/README.md)包含完整运行命令。

使用 Deep Agents 0.7.8 与项目原有锁定依赖，本地模型为 `qwen3.5:4b`。实际组合四项核心能力：Todo 规划、专项子 Agent、文件系统、Skills。加餐选用文件权限、状态流式输出，并参考评分闭环思路实现自定义 ResearchGate；没有接入官方 Rubric Middleware、新版 v3 Streaming、沙箱或交易 API。

浏览[课程目录](https://datawhalechina.github.io/deepagents-in-action/)，重点参考[文件权限](https://datawhalechina.github.io/deepagents-in-action/chapters/ch11-filesystem-permissions/)、[评分量规](https://datawhalechina.github.io/deepagents-in-action/chapters/ch13-grading-rubrics/)和[Streaming](https://datawhalechina.github.io/deepagents-in-action/chapters/ch14-streaming/)，实现时按本机版本源码核对接口。

## 数据采集与核验

2026-12-06 实际探测中，SEC companyfacts 返回 HTTP 403；Stooq 返回 HTTP 200 的浏览器验证 HTML，不能作为 CSV 使用。没有绕过限制或伪造结果。最终成功获取 [Yahoo 日线](https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=3mo&interval=1d)与 [Apple FY2026 Q4 官方披露](https://www.apple.com/newsroom/2026/11/apple-reports-fourth-quarter-results/)。

快照的行情区间为 2026-09-08—2026-12-04，共 63 个样本；财务期间截止 2026-09-26、披露于 2026-11-02。适配器明确固定这一版财务新闻稿，未自动发现最新财报。完整网络响应与 SHA256 留在本地，仓库快照只保存价格和提取的事实，不复制整篇文章。

数据进入模型前先由程序检查标的、币种、日期顺序、样本量、正价格、非有限值和来源指纹。纽约抓取当日的日线保守排除，避免使用进行中的 K 线。接口或页面结构异常时停止，不静默改用历史快照。

计算结果：最后原始收盘价 345.87 USD，区间复权价格变动 9.46%，年化历史波动率 21.49%，区间最大回撤 -4.88%，复权 MA20 为 351.12 USD。公式、数据模式和来源均写入报告；这些是历史样本描述，不是收益预测。

## Agent 工作流程

1. 应用取得数据并计算指标，生成只读 `/inputs/evidence.json`，将 Skill 副本放入独立工作区。
2. 主 Agent 显式启用 TodoListMiddleware，建立三项 pending 清单并逐项进入 in_progress。
3. 读取 `/skills/stock-review/SKILL.md` 与参考规则，按需将正文加入上下文。
4. 通过 task 委派 stock-analyst。分析员在独立上下文读取证据，写入 `/notes/research.md`。
5. 主 Agent 读取共享笔记，写 `/outputs/analysis.md`，读回后完成清单。
6. 应用将可信数值表和原始 Agent 文字组合成 `report.md`、`evidence.json` 和 `index.html`。

FilesystemBackend 使用 `virtual_mode=True`，工作区位于 `.task8-runs/`。主 Agent 只允许写最终分析，分析员只允许写研究笔记。输入、技能与其他角色产物的拒绝写入通过真实图测试验证。没有给 Agent 注册 shell 执行工具。

## 本机运行与验收

```sh
export PATH="$HOME/.local/bin:$PATH"
export NO_PROXY=127.0.0.1,localhost
export no_proxy="$NO_PROXY"
LANGSMITH_TRACING=true uv run --frozen --env-file .env python examples/task8/run.py \
  --output-dir .task8-runs/my-demo --serve
```

默认快照模式不依赖行情网站，仍然真实运行本地模型与工具；打开 <http://127.0.0.1:5188/> 查看结果。在线采集函数已单独实测，完整 Agent 验收使用此次实测快照。每次选择新输出目录，证据不会覆盖旧运行。

最终运行 24 次模型调用：主 Agent 21 次、分析员 3 次；实际工具 span 18 次。17 项综合检查通过，清单有 5 个实际变化版本。另有 5 次验收拦截与 2 次读取错误，模型收到反馈后完成修复；它们没有被从日志中抹掉。

LangSmith 项目 `deepagents-task8` 的最终 Trace 已导出核对，模型/工具计数、子 Agent 委派、Skill 加载、实际写入与读回均与本地记录对应。综合记录见[实验结果](experiment-results.json)。

## 踩坑与修正

- 第一份报告虽然通过初始形式检查，却把数字改写成中文重复列出，也把“本次材料未覆盖”说成“未公开”。扩展检查并收紧措辞约定，说明只看文件存在和 Todo 完成不够。
- 第二次运行仍跳过参考文件和读回步骤。加入 ResearchGate，缺少前置读取、跳过 Todo 状态或文字不合格时，返回具体反馈，工具尚未执行。
- 我将“目标价”等词一概拦截，误拒绝了“无法评估目标价”，导致修订循环触及运行上限。修正为区分否定陈述与实际建议，并补充反例测试；没有用提高运行上限掩盖问题。
- 最终运行曾猜错参考文件路径，并在委派前读取不存在的笔记。原始工具错误保留，模型随后修正路径并完成交接。
- 模型文字中的“较高”“稳健”“较大”属于定性归纳，缺少历史/同行基准，不能当作独立事实。文字规则不构成完整事实校验；本次人工对照来源与数值表复核，并在后续核验中保留这些范围限制。

## 测试与原项目保留

新增独立步变序列测试验证收益率、回撤、MA20 与波动率；另覆盖异常数据、纽约日期、页面变更失败、实际文件权限、中文数字与否定语义、HTML 转义。最终完整测试共 21 项通过，包含原有 6 项。

Task1 的前后端服务、报告校验值及 3 次成功历史运行保持一致；Task1–Task7 源码、原前端及根依赖锁文件未修改。Task8 报告使用独立 5188 端口。

查看[实测报告](research-report.md)、[结营 Demo](demo.md)、[学习心得](learning-reflections.md)与[课程反馈](course-feedback.md)。
