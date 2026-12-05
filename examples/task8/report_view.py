"""Render a self-contained research page and a Markdown report from measured data."""

from html import escape
import json
from pathlib import Path


def render(data, metrics, analysis: str, mode: str, output: Path):
    f, m = data["financials"], metrics
    price_url, filing_url = (s["url"] for s in data["sources"])
    report = f"""# AAPL 股票研究简报

- 数据模式：{mode}；抓取时间：{data['fetched_at']}
- 行情区间：{m['price_start']} 至 {m['price_end']}，{m['daily_bars']} 个日线样本；币种 USD
- 财务期间：{f['period']}，截止 {f['period_end']}；披露日 {f['published']}

## 程序计算与来源事实

| 指标 | 数值 | 口径 |
| --- | --- | --- |
| 最后原始收盘价 | {m['last_close_usd']:.2f} USD | Yahoo close |
| 区间复权价格变动 | {m['adjusted_price_change_pct']:.2f}% | 末/初复权收盘价减一 |
| 年化历史波动率 | {m['daily_return_sample_volatility_annualized_pct']:.2f}% | 日简单收益样本标准差 × √252 |
| 区间最大回撤 | {m['max_drawdown_pct']:.2f}% | 复权价格相对历史峰值 |
| 复权 MA20 | {m['adjusted_ma20_usd']:.2f} USD | 最后 20 个样本均值 |
| 季度营收 | {f['quarter_revenue_usd_billion']:.2f} 十亿美元 | 公司披露 |
| 营收同比 | {f['revenue_yoy_reported_pct']:.2f}% | 公司披露、已四舍五入 |
| 季度毛利率 | {f['gross_margin_reported_pct']:.2f}% | 公司披露，含关税退款利好 |
| 季度稀释 EPS | {f['diluted_eps_usd']:.2f} USD | 公司披露，含关税退款利好 |
| 季度经营现金流 | {f['quarter_operating_cashflow_usd_billion']:.2f} 十亿美元 | 公司披露 |

## Agent 文字分析

{analysis.strip()}

## 数据来源与局限

- [Yahoo 日线接口]({price_url})：非正式接口；复权数据由提供者计算，可能修订。区间价格变动不等于未来收益。
- [Apple 官方财务披露]({filing_url})：固定 FY2026 Q4 材料，非自动发现的最新财报；未包含资产负债表或估值模型。
- 数值来自程序与来源事实，文字为研究归纳。未提供目标价、仓位或交易执行。
"""
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.md").write_text(report, encoding="utf-8")
    (output / "evidence.json").write_text(json.dumps({"data": data, "metrics": metrics, "mode": mode}, ensure_ascii=False, indent=2), encoding="utf-8")
    prices = [r["adjusted_close"] for r in data["prices"]]
    low, high = min(prices), max(prices)
    points = " ".join(f"{30 + i * 840 / (len(prices)-1):.2f},{180 - (p-low)/max(high-low,1e-9)*145:.2f}" for i,p in enumerate(prices))
    chart = f'<svg viewBox="0 0 900 230" role="img" aria-label="AAPL 区间复权收盘价走势图"><path d="M30 185H870" stroke="#dbe5ee"/><polyline points="{points}" fill="none" stroke="#2463b9" stroke-width="3"/><text x="30" y="215">{m["price_start"]}</text><text x="760" y="215">{m["price_end"]}</text><text x="30" y="23">USD · {low:.2f}—{high:.2f}</text></svg>'
    def card(label, value, hint):
        return f'<div class="card"><span>{escape(label)}</span><strong>{escape(value)}</strong><small>{escape(hint)}</small></div>'
    cards = "".join([
        card("最后收盘价", f"${m['last_close_usd']:.2f}", m["price_end"] + " · USD"),
        card("区间复权价格变动", f"{m['adjusted_price_change_pct']:+.2f}%", str(m["daily_bars"]) + " 个日线样本"),
        card("年化历史波动率", f"{m['daily_return_sample_volatility_annualized_pct']:.2f}%", "日收益样本标准差 × √252"),
        card("区间最大回撤", f"{m['max_drawdown_pct']:.2f}%", "所选区间 · 复权价格"),
    ])
    blocks = []
    for paragraph in analysis.strip().split("\n\n"):
        if paragraph.startswith("# "):
            continue  # The page already has its own title; retain raw text in Markdown.
        if paragraph.startswith("## ") and "\n" in paragraph:
            heading, body = paragraph.split("\n", 1)
            blocks.append(f'<h3>{escape(heading.lstrip("# "))}</h3><p>{escape(body)}</p>')
        elif paragraph.startswith("## "):
            blocks.append(f'<h3>{escape(paragraph.lstrip("# "))}</h3>')
        else:
            blocks.append(f'<p>{escape(paragraph)}</p>')
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><title>AAPL 股票研究简报 · Task8</title>
<style>body{{margin:0;background:#f3f6fa;color:#15273c;font:16px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}}main{{max-width:1120px;margin:42px auto;padding:0 26px}}header{{display:flex;align-items:center;justify-content:space-between;gap:20px}}h1{{font-size:34px;letter-spacing:-1px;margin:5px 0}}.eyebrow{{color:#3566a2;letter-spacing:2px;font-size:13px;font-weight:700}}.sub,small{{color:#617287}}.badge{{background:#e2ecfb;border:1px solid #c3d9f6;border-radius:24px;padding:7px 17px;white-space:nowrap}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin:26px 0}}.card,.panel{{background:white;border:1px solid #e0e7ef;border-radius:14px;padding:22px}}.card span,.card small{{display:block}}.card strong{{font-size:31px;display:block;margin:10px 0}}h2{{font-size:21px;margin:0 0 12px}}h3{{font-size:18px;margin:19px 0 6px}}p{{white-space:pre-wrap;margin:8px 0 18px}}.grid{{display:grid;grid-template-columns:1.6fr 1fr;gap:18px}}.panel{{margin-bottom:18px}}svg{{width:100%;font:13px sans-serif;fill:#617287}}dl{{display:grid;grid-template-columns:1fr auto;margin:0}}dt,dd{{padding:9px 0;border-bottom:1px solid #eef2f7;margin:0}}dd{{font-weight:650}}a{{color:#245eaa;text-decoration:none}}nav a{{margin-right:22px}}footer{{font-size:13px;color:#617287;margin:20px 0}}@media(max-width:780px){{.cards{{grid-template-columns:repeat(2,1fr)}}.grid{{grid-template-columns:1fr}}header{{align-items:flex-start;flex-direction:column}}h1{{font-size:28px}}}}</style>
<main><header><div><div class="eyebrow">DEEP AGENTS · TASK 08</div><h1>AAPL 股票研究简报</h1><div class="sub">证据先行 · 数值由程序计算，文字由 Agent 整理</div></div><div class="badge">{escape(mode)} · 行情截至 {m['price_end']}</div></header>
<div class="cards">{cards}</div><div class="grid"><section class="panel"><h2>价格轨迹</h2><small>Yahoo 提供的复权收盘价 · {m['price_start']}—{m['price_end']}</small>{chart}</section>
<section class="panel"><h2>公司已披露事实</h2><small>{f['period']} · 截止 {f['period_end']}</small><dl><dt>季度营收</dt><dd>${f['quarter_revenue_usd_billion']:.2f}B</dd><dt>营收同比</dt><dd>{f['revenue_yoy_reported_pct']:.2f}%</dd><dt>季度毛利率</dt><dd>{f['gross_margin_reported_pct']:.2f}%</dd><dt>季度稀释 EPS</dt><dd>${f['diluted_eps_usd']:.2f}</dd><dt>季度经营现金流</dt><dd>${f['quarter_operating_cashflow_usd_billion']:.2f}B</dd></dl></section></div>
<article class="panel"><h2>研究观察与核验</h2>{''.join(blocks)}</article><section class="panel"><h2>数据与使用范围</h2><p>抓取：{escape(data['fetched_at'])}；财务披露：{f['published']}。基本面为固定 FY2026 Q4 官方材料，未自动发现最新财报。Yahoo 接口可用性与复权值可能变化。历史区间不代表未来表现。</p><nav><a href="{escape(price_url,quote=True)}">行情来源 ↗</a><a href="{escape(filing_url,quote=True)}">Apple 官方披露 ↗</a><a href="report.md">Markdown 报告 ↓</a><a href="evidence.json">数据与指标 JSON ↓</a></nav></section><footer>v1.8 课程综合项目 · 规划 / 子 Agent / 文件系统 / Skills · 研究展示，无交易执行功能</footer></main></html>'''
    (output / "index.html").write_text(page, encoding="utf-8")
