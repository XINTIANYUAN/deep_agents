"""Fetch attributed AAPL evidence and calculate metrics without an LLM."""

from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
import httpx

PRICE_URL = "https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=3mo&interval=1d"
FILING_URL = "https://www.apple.com/newsroom/2026/11/apple-reports-fourth-quarter-results/"
SNAPSHOT = Path(__file__).with_name("data") / "aapl-snapshot.json"


def digest(data: bytes):
    return hashlib.sha256(data).hexdigest()


def parse_prices(raw: dict, fetched_at: str):
    result = raw["chart"]["result"][0]
    meta = result["meta"]
    if meta["symbol"] != "AAPL" or meta["currency"] != "USD":
        raise ValueError("Expected AAPL prices in USD")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    today = datetime.fromisoformat(fetched_at).astimezone(zone).date()
    quote = result["indicators"]["quote"][0]
    adjusted = result["indicators"]["adjclose"][0]["adjclose"]
    timestamps = result["timestamp"]
    if not (len(timestamps) == len(quote["close"]) == len(adjusted)):
        raise ValueError("Price arrays have inconsistent lengths")
    rows = []
    for i, stamp in enumerate(timestamps):
        day = datetime.fromtimestamp(stamp, zone).date()
        # Conservatively omit today's NY bar, even after close, to avoid intraday data.
        if day >= today:
            continue
        close, adj = quote["close"][i], adjusted[i]
        if close is None or adj is None:
            raise ValueError(f"Incomplete historical bar: {day}")
        rows.append({"date": day.isoformat(), "close": float(close), "adjusted_close": float(adj)})
    return rows


def parse_filing(html: str):
    soup = BeautifulSoup(html, "html.parser")
    text = (soup.find("article") or soup).get_text(" ", strip=True)
    def value(pattern):
        match = re.search(pattern, text, re.I)
        if not match:
            raise ValueError("Official release format changed; manual verification required: " + pattern)
        return float(match.group(1).replace(",", ""))
    # A versioned adapter, deliberately not advertised as latest-filing discovery.
    if "September 26, 2026" not in text or "November 2, 2026" not in text:
        raise ValueError("Expected the versioned Apple FY2026 Q4 release")
    return {
        "period": "FY2026 Q4", "period_end": "2026-09-26", "published": "2026-11-02",
        "quarter_revenue_usd_billion": value(r"quarterly revenue of \$([\d,.]+) billion"),
        "revenue_yoy_reported_pct": value(r"quarterly revenue of \$[\d,.]+ billion, up ([\d.]+) percent"),
        "gross_margin_reported_pct": value(r"gross margin was ([\d.]+) percent"),
        "diluted_eps_usd": value(r"Diluted earnings per share was \$([\d.]+)"),
        "eps_yoy_reported_pct": value(r"Diluted earnings per share was \$[\d.]+, up ([\d.]+) percent"),
        "quarter_operating_cashflow_usd_billion": value(r"generated \$([\d.]+) billion in operating cash flow during the quarter"),
        "annual_revenue_usd_billion": value(r"fiscal 2026, with all-time record revenue of \$([\d,.]+) billion"),
        "tariff_refund_gross_margin_approx_percentage_points": value(r"favorable impact of approximately ([\d.]+) percentage point"),
        "tariff_refund_eps_usd": value(r"favorable impact of \$([\d.]+) from tariff refunds"),
    }


def validate(data):
    if data.get("symbol") != "AAPL" or data.get("currency") != "USD":
        raise ValueError("This version supports AAPL/USD only")
    rows = data["prices"]
    if len(rows) < 40:
        raise ValueError("At least 40 completed daily bars are required")
    dates = [r["date"] for r in rows]
    if dates != sorted(set(dates)):
        raise ValueError("Prices must have unique increasing dates")
    cutoff = datetime.fromisoformat(data["fetched_at"]).date().isoformat()
    for row in rows:
        datetime.strptime(row["date"], "%Y-%m-%d")
        if row["date"] > cutoff or any(not math.isfinite(row[k]) or row[k] <= 0 for k in ["close", "adjusted_close"]):
            raise ValueError("Invalid price or future date")
    facts = data["financials"]
    if not facts["period_end"] <= facts["published"] <= cutoff:
        raise ValueError("Financial publication dates are inconsistent")
    for k, v in facts.items():
        if isinstance(v, (int, float)) and (not math.isfinite(v) or v < 0):
            raise ValueError("Invalid financial fact: " + k)
    if not 0 <= facts["gross_margin_reported_pct"] <= 100:
        raise ValueError("Invalid gross margin")
    if not data.get("sources") or not all(re.fullmatch(r"[0-9a-f]{64}", s["raw_sha256"]) for s in data["sources"]):
        raise ValueError("Source provenance is missing")


def calculate(data):
    validate(data)
    values = [r["adjusted_close"] for r in data["prices"]]
    returns = [b / a - 1 for a, b in zip(values, values[1:])]
    peak, drawdown = values[0], 0.0
    for value in values:
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
    return {
        "price_start": data["prices"][0]["date"], "price_end": data["prices"][-1]["date"],
        "daily_bars": len(values), "last_close_usd": round(data["prices"][-1]["close"], 2),
        "last_adjusted_close_usd": round(values[-1], 2),
        "adjusted_price_change_pct": round((values[-1] / values[0] - 1) * 100, 2),
        "daily_return_sample_volatility_annualized_pct": round(statistics.stdev(returns) * math.sqrt(252) * 100, 2),
        "max_drawdown_pct": round(drawdown * 100, 2),
        "adjusted_ma20_usd": round(statistics.mean(values[-20:]), 2),
        "price_basis": "Yahoo adjusted close for returns, volatility, drawdown and MA20; raw close displayed separately",
    }


def acquire(mode: str, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    if mode == "snapshot":
        raw = SNAPSHOT.read_bytes()
        data = json.loads(raw)
        validate(data)
        return data, {"mode": "snapshot", "snapshot_sha256": digest(raw)}
    fetched = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    sources, payloads = [], {}
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "DeepAgentsCourse/1.8 educational research"}) as client:
        for name, url in [("yahoo-prices", PRICE_URL), ("apple-fy2026q4", FILING_URL)]:
            response = client.get(url)
            response.raise_for_status()
            content = response.content
            (output / (name + ".raw")).write_bytes(content)
            payloads[name] = content
            sources.append({"id": name, "url": url, "fetched_at": fetched, "raw_sha256": digest(content)})
    data = {"symbol": "AAPL", "company": "Apple Inc.", "currency": "USD", "fetched_at": fetched,
            "prices": parse_prices(json.loads(payloads["yahoo-prices"]), fetched),
            "financials": parse_filing(payloads["apple-fy2026q4"].decode("utf-8")), "sources": sources}
    validate(data)
    return data, {"mode": "live", "financial_adapter": "fixed FY2026 Q4 official release; not latest-filing discovery"}
