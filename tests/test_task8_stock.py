"""Deterministic data-quality, numerical and actual file-permission checks."""

from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
import sys

import pytest
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.messages import AIMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/task8"))
from data_engine import SNAPSHOT, calculate, parse_filing, parse_prices, validate
from report_view import render
from run import write_permissions
from research_gate import analysis_issues, has_trade_instruction
from scripted_model import ScriptedModel, call


def snapshot():
    return json.loads(SNAPSHOT.read_text())


def test_known_step_series_metrics_and_price_basis():
    data = snapshot()
    data["prices"] = [{"date": (date(2026, 10, 1) + timedelta(days=i)).isoformat(),
                       "adjusted_close": 100.0 if i < 20 else 50.0,
                       "close": 102.0 if i < 20 else 52.0} for i in range(40)]
    result = calculate(data)
    assert result["adjusted_price_change_pct"] == -50
    assert result["max_drawdown_pct"] == -50
    assert result["adjusted_ma20_usd"] == 50
    assert result["last_close_usd"] == 52
    # For one -50% return among 39 returns, sample variance is 0.25 / 39.
    assert result["daily_return_sample_volatility_annualized_pct"] == round(50 * math.sqrt(252 / 39), 2)


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_reject_invalid_prices(value):
    data = snapshot()
    data["prices"][0]["adjusted_close"] = value
    with pytest.raises(ValueError):
        validate(data)


def test_reject_duplicate_dates_and_insufficient_samples():
    data = snapshot()
    data["prices"][1]["date"] = data["prices"][0]["date"]
    with pytest.raises(ValueError):
        calculate(data)
    data["prices"] = data["prices"][:5]
    with pytest.raises(ValueError):
        calculate(data)


def test_reject_future_prices_and_financial_publication():
    data = snapshot()
    data["prices"][-1]["date"] = "2099-01-01"
    with pytest.raises(ValueError):
        validate(data)
    data = snapshot()
    data["financials"]["published"] = "2099-01-01"
    with pytest.raises(ValueError):
        validate(data)


def test_price_parser_omits_current_new_york_day():
    raw = {"chart": {"result": [{"meta": {"symbol": "AAPL", "currency": "USD", "exchangeTimezoneName": "America/New_York"},
        "timestamp": [int(datetime.fromisoformat(d).timestamp()) for d in ["2026-12-03T14:30:00+00:00", "2026-12-04T14:30:00+00:00"]],
        "indicators": {"quote": [{"close": [100, 101]}], "adjclose": [{"adjclose": [99, 100]}]}}]}}
    assert parse_prices(raw, "2026-12-04T23:00:00+08:00") == [{"date": "2026-12-03", "close": 100, "adjusted_close": 99}]


def test_official_adapter_fails_when_page_is_not_expected_release():
    with pytest.raises(ValueError, match="versioned"):
        parse_filing("<article>Unexpected page or access denied</article>")


@pytest.mark.parametrize("path", ["/inputs/evidence.json", "/skills/stock-review/SKILL.md", "/notes/research.md"])
def test_actual_graph_denies_protected_writes_but_allows_own_report(tmp_path, path):
    protected = tmp_path / path.lstrip("/")
    protected.parent.mkdir(parents=True)
    protected.write_text("original evidence")
    fake = ScriptedModel(replies=[call("write_file", {"file_path": path, "content": "overwrite"}, "blocked"),
        call("write_file", {"file_path": "/outputs/analysis.md", "content": "allowed report"}, "allowed"), AIMessage(content="done")])
    agent = create_deep_agent(model=fake, backend=FilesystemBackend(root_dir=tmp_path, virtual_mode=True),
                              permissions=write_permissions("/outputs/analysis.md"))
    result = agent.invoke({"messages": [{"role": "user", "content": "exercise permission boundaries"}]})
    assert protected.read_text() == "original evidence"
    assert (tmp_path / "outputs/analysis.md").read_text() == "allowed report"
    assert any(m.type == "tool" and "permission denied" in m.text for m in result["messages"])


def test_html_export_escapes_analysis_and_exposes_artifacts(tmp_path):
    data = snapshot()
    render(data, calculate(data), "## 企业经营观察\n\n<script>alert('x')</script>", "snapshot", tmp_path)
    html = (tmp_path / "index.html").read_text()
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "report.md" in html and "evidence.json" in html
    assert data["financials"]["period_end"] in html


def test_quality_gate_detects_chinese_numeric_bypass_and_unprovided_claim():
    text = "## 企业经营观察\n季度毛利率四成八，关税退款利好每股收益。\n## 价格与风险\n未公开资产负债表。\n## 后续核验\n核验。"
    issues = analysis_issues(text)
    assert any("数值" in i for i in issues) and any("未公开" in i for i in issues)


def test_quality_gate_does_not_reject_unavailable_target_price_statement():
    assert not has_trade_instruction("本次材料无法进行目标价评估。")
    assert not has_trade_instruction("不建议买入。")
    assert has_trade_instruction("建议买入。")
    assert has_trade_instruction("不提供目标价，但建议买入。")
