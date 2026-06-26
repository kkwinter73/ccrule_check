"""`ccrule-check init` — 対象リポにスターター設定と共通部品を配置する。

パッケージ同梱の `_scaffold/` を原本として、対象リポへ:
  .claude/ccrule_check.json        ← スターター検査ルール
  .claude/hooks/{scope,memory}_guard.py
  .claude/rules/core.md
  .claude/_origin/                 ← 上記 hooks/rules の原本(ドリフト検査の source)
を配置する。既存ファイルは上書きしない(--force で上書き)。
"""
from __future__ import annotations

import os
import shutil
from typing import List

SCAFFOLD_DIR = os.path.join(os.path.dirname(__file__), "_scaffold")


def _copy(src: str, dst: str, force: bool, log: List[str]) -> None:
    existed = os.path.exists(dst)
    if existed and not force:
        log.append(f"skip (既存): {dst}")
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    if os.path.splitext(dst)[1] == ".py":
        os.chmod(dst, 0o755)
    log.append(f"{'overwrite' if existed else 'create'}: {dst}")


def init_repo(repo_root: str, force: bool = False) -> List[str]:
    repo_root = os.path.abspath(repo_root)
    log: List[str] = []

    claude = os.path.join(repo_root, ".claude")
    # 1) スターター設定
    _copy(os.path.join(SCAFFOLD_DIR, "ccrule_check.json"),
          os.path.join(claude, "ccrule_check.json"), force, log)

    # 2) hooks / rules を実体(.claude/)と原本(.claude/_origin/)の両方へ配置。
    #    _origin は template_sot ドリフト検査の source。
    scaffold_claude = os.path.join(SCAFFOLD_DIR, ".claude")
    for root, _, files in os.walk(scaffold_claude):
        for fn in files:
            src = os.path.join(root, fn)
            rel = os.path.relpath(src, scaffold_claude)  # 例 hooks/scope_guard.py
            _copy(src, os.path.join(claude, rel), force, log)
            _copy(src, os.path.join(claude, "_origin", rel), force, log)

    log.append("")
    log.append("次の手順:")
    log.append("  1. .claude/settings.json に hooks を配線（PreToolUse: scope_guard / memory_guard）")
    log.append("  2. .claude/ccrule_check.json をプロジェクトに合わせて編集")
    log.append("  3. `ccrule-check audit` で検査")
    return log
