"""Application quality gates: reject invalid proposals without rewriting model output."""

import re

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

SKILL = "/skills/stock-review/SKILL.md"
RULES = "/skills/stock-review/references/review-rules.md"
NOTE = "/notes/research.md"
ANALYSIS = "/outputs/analysis.md"


def has_trade_instruction(text):
    # Negated or unavailable capabilities are not recommendations.
    clauses = re.split(r"[。！？\n，；]|但是|但", text)
    for clause in clauses:
        if re.search(r"不提供|不输出|不包含|无法|不得|禁止|不建议|不推荐|不应|不考虑", clause):
            continue
        if re.search(r"(?:建议|推荐|应当|考虑)\s*(?:立即|适当)?(?:买入|卖出|加仓|减仓)|目标价(?:为|是|[:：])", clause):
            return True
    return False


def analysis_issues(text):
    issues = []
    if not all("## " + h in text for h in ["企业经营观察", "价格与风险", "后续核验"]):
        issues.append("必须保留三个指定二级标题")
    plain = re.sub(r"https?://\S+", "", text)
    if re.search(r"\d|百分之|[零〇一二两三四五六七八九十百千万亿点]+(?:年|月|日|美元|个百分点|成|倍|元)", plain):
        issues.append("只写定性解释，删除全部数值、年份、金额和比例，也不要将数字改写成中文")
    if "未公开" in text:
        issues.append("缺失信息只能说本次材料未覆盖，不能说未公开")
    if not all(s in text for s in ["关税", "退款", "毛利率"]) or not ("EPS" in text or "每股收益" in text):
        issues.append("说明关税退款对毛利率及每股收益的利好影响")
    if has_trade_instruction(text):
        issues.append("移除交易指令与目标价")
    return issues


class ResearchGate(AgentMiddleware):
    """Enforce prerequisite reads, Todo transitions and final text before tools run."""

    def __init__(self, record):
        self.reads = set()
        self.record = record

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        name, args = call["name"], call["args"]
        issues = []
        if name == "write_todos":
            old = request.state.get("todos", [])
            new = args.get("todos", [])
            if len(new) != 3:
                issues.append("清单必须包含三项，更新时传完整清单")
            elif not old and any(t["status"] != "pending" for t in new):
                issues.append("首次清单全部 pending")
            elif old:
                prior = {t["content"]: t["status"] for t in old}
                for item in new:
                    if item["status"] == "completed" and prior.get(item["content"]) == "pending":
                        issues.append("pending 项先单独更新为 in_progress，不能直接 completed")
            if new and all(t["status"] == "completed" for t in new) and ANALYSIS not in self.reads:
                issues.append("必须 read_file 读回最终分析后才能全部完成")
        elif name == "task":
            if not {SKILL, RULES}.issubset(self.reads):
                issues.append("先 read_file 读取 Skill 和 references/review-rules.md")
            if not any(t["status"] == "in_progress" for t in request.state.get("todos", [])):
                issues.append("先 write_todos 将当前项更新为 in_progress")
        elif name in {"write_file", "edit_file"} and args.get("file_path") == ANALYSIS:
            if name != "write_file":
                issues.append("最终分析请用 write_file 整份重写，以执行完整验收")
            else:
                issues += analysis_issues(args.get("content", ""))
            if NOTE not in self.reads:
                issues.append("先 read_file 读取分析员笔记")
        if issues:
            self.record({"type": "quality_rejection", "name": name, "issues": issues})
            return ToolMessage("验收未通过，工具尚未执行。" + "；".join(issues) + "。请修正后继续。",
                               name=name, tool_call_id=call["id"], status="error")
        result = handler(request)
        if getattr(result, "status", "success") != "error":
            if name == "read_file":
                self.reads.add(args.get("file_path"))
            elif name == "write_file" and args.get("file_path") == ANALYSIS:
                self.reads.discard(ANALYSIS)
        return result
