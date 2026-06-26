"""Claude Code のセッション記録(JSONL transcript)の探索と解析。

格納場所: ~/.claude/projects/<slug>/<session-id>.jsonl
  slug は作業ディレクトリの絶対パスの英数字以外を '-' に置換したもの。

各行は1イベント。assistant イベントは message.content[] に tool_use ブロックを持つ。
  tool_use: {"type":"tool_use","name":"Read","input":{"file_path":"/abs/path"}, ...}

既知の制限:
  - サブエージェント(Agent/Task)内の Read は別 transcript に記録され、主 transcript には現れない。
    → reads 検査はメインセッションでの Read を対象とする。
"""
from __future__ import annotations

import glob
import json
import os
import re
from dataclasses import dataclass
from typing import List, Optional

READ_TOOLS = {"Read", "NotebookRead"}
EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

_PATH_KEYS = ("file_path", "notebook_path", "path")


@dataclass
class ToolEvent:
    seq: int            # transcript 内の出現順(0始まり)
    name: str           # ツール名
    file_path: Optional[str]  # 絶対パス(取得できれば)


def slug_for_repo(repo_root: str) -> str:
    abspath = os.path.abspath(repo_root)
    return re.sub(r"[^A-Za-z0-9]", "-", abspath)


def projects_dir() -> str:
    return os.path.expanduser(os.path.join("~", ".claude", "projects"))


def find_transcripts(repo_root: str) -> List[str]:
    """repo に対応する transcript を新しい順で返す。"""
    d = os.path.join(projects_dir(), slug_for_repo(repo_root))
    if not os.path.isdir(d):
        return []
    files = glob.glob(os.path.join(d, "*.jsonl"))
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files


def latest_transcript(repo_root: str) -> Optional[str]:
    files = find_transcripts(repo_root)
    return files[0] if files else None


def _extract_path(tool_input: dict) -> Optional[str]:
    if not isinstance(tool_input, dict):
        return None
    for k in _PATH_KEYS:
        v = tool_input.get(k)
        if isinstance(v, str) and v:
            return v
    return None


def parse_tool_events(transcript_path: str) -> List[ToolEvent]:
    """transcript を読み、tool_use を出現順に ToolEvent 列で返す。"""
    events: List[ToolEvent] = []
    seq = 0
    with open(transcript_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("type") != "assistant":
                continue
            msg = obj.get("message")
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                name = block.get("name")
                if name not in READ_TOOLS and name not in EDIT_TOOLS:
                    continue
                fp = _extract_path(block.get("input") or {})
                events.append(ToolEvent(seq=seq, name=name, file_path=fp))
                seq += 1
    return events
