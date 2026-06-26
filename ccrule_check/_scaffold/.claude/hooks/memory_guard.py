#!/usr/bin/env python3
"""memory_guard — reminder 型ガード(§5-3)。

個人メモリ(~/.claude/.../memory/)への書き込みを止めずに、注意文を文脈へ注入する
speed-bump(減速帯)。「内容が横断知識か、その場限りのメモか」は機械では確実に
分類できない(弱点C)ため block しない。エージェントは書き込み直前に注意文を読み、
横断知識なら共有SoTへ振り直し、その場限りのメモなら続行する。

「判定不能だからこそ、判断材料を渡す」という設計。正規用途(その場限りのメモ)を
殺さないことが reminder 型の肝。

PreToolUse hook プロトコル:
  注意の注入は stdout に additionalContext を含む JSON を返す(permissionは許可のまま)。
"""
from __future__ import annotations

import json
import os
import sys

WRITE_TOOLS = {"Write", "Edit", "MultiEdit"}

# 横断・恒久知識を匂わせる語。素朴な検出で十分(防ぎたいのは善意のうっかり=§5-2 原則5)。
KNOWLEDGE_HINTS = ("決定", "方針", "決めた", "やらない", "規約", "契約", "ADR",
                   "decision", "convention", "always", "never")


def is_personal_memory(path: str) -> bool:
    norm = path.replace("\\", "/")
    return "/.claude/" in norm and "/memory/" in norm


def emit_reminder(text: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": text,
        }
    }))
    sys.exit(0)


def main() -> None:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        sys.exit(0)

    if event.get("tool_name") not in WRITE_TOOLS:
        sys.exit(0)

    tool_input = event.get("tool_input") or {}
    file_path = tool_input.get("file_path") or ""
    if not is_personal_memory(file_path):
        sys.exit(0)

    content = tool_input.get("content") or tool_input.get("new_string") or ""
    if not any(h in content for h in KNOWLEDGE_HINTS):
        sys.exit(0)  # その場限りのメモらしい → 黙って通す

    emit_reminder(
        "【注意】個人メモリに恒久知識らしき内容を書こうとしています。\n"
        "横断・恒久の決定や規約なら、個人メモリではなく共有SoT"
        "(docs/adr/ や設計書)へ書いてください(§3-1 / §4-2)。\n"
        "このセッション限りの作業メモなら、そのまま続行して構いません。"
    )


if __name__ == "__main__":
    main()
