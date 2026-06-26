#!/usr/bin/env python3
"""scope_guard — block 型ガード(§5-2)。

担当リポの外への書き込みを拒否する。「1セッション=1担当リポ」(§6-1)を
散文の規約ではなくツール呼び出しレベルで物理的に裏打ちするための hook。

判定は機械的に確実(パスがリポ root 配下か否か)なので block 型が妥当。
取りこぼし(false negative=担当外への書き込みを見逃す)が事故になるため、
判定を構造化入力(tool_input.file_path)だけに絞っている。

例外: cross-repo-allowlist に列挙された相対パス接頭辞だけは越境を許可する。

Claude Code の PreToolUse hook プロトコル:
  stdin に JSON(tool_name, tool_input, cwd ...)が渡る。
  拒否は stdout に permissionDecision="deny" の JSON を返す。
"""
from __future__ import annotations

import json
import os
import sys

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def emit_deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def load_allowlist(repo_root: str) -> list[str]:
    path = os.path.join(repo_root, ".claude", "cross-repo-allowlist")
    if not os.path.isfile(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(line)
    return out


def main() -> None:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        sys.exit(0)  # 解析不能なら通す(環境差で握りつぶさない=安全側)

    if event.get("tool_name") not in WRITE_TOOLS:
        sys.exit(0)

    file_path = (event.get("tool_input") or {}).get("file_path")
    if not file_path:
        sys.exit(0)

    repo_root = os.path.abspath(event.get("cwd") or os.getcwd())
    target = os.path.abspath(os.path.join(repo_root, file_path))

    # リポ root 配下なら常に許可。
    if target == repo_root or target.startswith(repo_root + os.sep):
        sys.exit(0)

    # 越境でも allowlist の接頭辞に一致すれば許可。
    for prefix in load_allowlist(repo_root):
        allowed = os.path.abspath(os.path.join(repo_root, prefix))
        if target == allowed or target.startswith(allowed + os.sep):
            sys.exit(0)

    emit_deny(
        f"担当外パスへの書き込みです: {file_path}\n"
        "1セッション=1担当リポ。他リポの変更はその場で書かず Issue を立てて引き継いでください。"
    )


if __name__ == "__main__":
    main()
