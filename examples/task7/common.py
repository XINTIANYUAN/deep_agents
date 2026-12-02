"""Shared local model and evidence helpers for Task7."""

from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from langchain_core.messages import AIMessage, ToolMessage
from langchain_openai import ChatOpenAI


def model():
    return ChatOpenAI(
        model=os.getenv("TASK7_MODEL", "qwen3.5:4b"),
        base_url=os.getenv("TASK7_BASE_URL", "http://127.0.0.1:11434/v1"),
        api_key=os.getenv("TASK7_API_KEY", "ollama"),
        temperature=0, timeout=120, max_retries=1,
    )


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def save(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def conversation(state):
    messages = state["messages"]
    calls = [c for m in messages if isinstance(m, AIMessage) for c in m.tool_calls]
    return {
        "messages": [m.model_dump(mode="json") for m in messages],
        "tool_counts": dict(Counter(c["name"] for c in calls)),
        "tool_calls": calls,
        "tool_results": [{"name": m.name, "status": m.status, "text": m.text}
                         for m in messages if isinstance(m, ToolMessage)],
        "answer": messages[-1].text,
    }
