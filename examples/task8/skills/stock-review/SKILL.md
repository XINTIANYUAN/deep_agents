---
name: stock-review
description: 当用户要求撰写股票研究简报、核对财报与行情口径、整理证据和风险时使用。适用于本项目的 AAPL 研究流程。
---

# 股票研究简报

正文标记：TASK8_STOCK_REVIEW_BODY

1. 阅读 `/skills/stock-review/references/review-rules.md`。
2. 使用 stock-analyst 子 Agent 读取 `/inputs/evidence.json`，写入 `/notes/research.md`。子任务仅收集证据与局限，不给买卖指令。
3. 主 Agent 读回笔记，将中文文字分析保存为 `/outputs/analysis.md`，只包含三个二级标题：企业经营观察、价格与风险、后续核验。
4. 文字分析只写定性解释，不罗列金额、比率或日期；阿拉伯数字和中文数字都不写，禁止把数字转换成中文绕过要求。数值表已由应用生成，无需重复。每节写一小段，总计不超过 500 字。
5. 必须说明本季毛利率和 EPS 含关税退款利好，价格区间变化不代表未来表现，并列出需要继续核验的事项。
6. 读回分析文件，检查三个标题与证据覆盖，再将主 Agent 待办全部标为 completed。
7. 缺失资料表述为「本次材料未覆盖」，不得称为「未公开」。价格样本称「所选区间」，不混同公司财季。
