# Task8 结营 Demo

## 演示目标

展示一个范围清晰、可复现的 AAPL 股票研究助手，说明规划、子 Agent、文件系统与 Skills 怎样共同产出有来源的中文报告。首版只支持 AAPL/USD，基本面为固定版本的官方材料。

![本机实际报告页面](demo-dashboard.png)

## 三分钟展示顺序

1. 打开[项目 README](../../examples/task8/README.md)，说明输入、输出、本地模型与默认快照模式。
2. 在项目根目录执行：

   ```sh
   export PATH="$HOME/.local/bin:$PATH"
   export NO_PROXY=127.0.0.1,localhost
   export no_proxy="$NO_PROXY"
   uv run --frozen --env-file .env python examples/task8/run.py \
     --output-dir .task8-runs/class-demo --serve
   ```

3. 展示终端的计划与工具：pending → in_progress → completed，Skill/reference 读取，task 委派和文件读回。
4. 打开 <http://127.0.0.1:5188/>，展示行情区间、指标、财务期间和 Agent 文字；解释数值表由程序计算。
5. 点击 Markdown 与 JSON 入口，查看来源 URL、抓取日期和指标。对照 `/notes/research.md` 与 `/outputs/analysis.md`，说明共享文件与角色写入权限。
6. 展示[实验结果](experiment-results.json)及 LangSmith 项目 `deepagents-task8` 的本次 Trace，说明 5 次验收反馈和 2 次读取错误如何被修正。

展示前使用未创建过的输出目录；已有报告服务占用 5188 时，可先在其终端 Ctrl+C，再启动新演示。仅浏览报告可直接打开本次生成的 `index.html`，无需服务器。

## 不运行模型也能查看

v1.8 Release 附有 `task8-demo-v1.8.zip`，解压后直接打开 `index.html`。其中是本次实际生成的 HTML、Markdown、分析原稿与证据 JSON，不包含 Key 或私有 Trace。仓库另保留[实测报告](research-report.md)和本页截图。

## 验收对照

| 要求 | 本次产出 |
| --- | --- |
| 至少三项课程能力 | 规划、子 Agent、文件系统、Skills 四项均有实际调用 |
| 可运行项目与清晰 README | 独立代码目录、锁定环境、快照/在线模式与输出说明 |
| 演示材料 | 本机截图、可复现步骤、离线展示包、实测报告与 JSON |
| 反馈 | 中文学习笔记、学习心得与课程反馈 |

上述 GitHub 材料可直接用于结营提交。
