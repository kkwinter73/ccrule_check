"""reads 検査 — 「編集前に必須ドキュメントが読まれたか」(チェッカーの中核, decision 0002)。

transcript の Read/Edit イベントを出現順に並べ、`when_edit_glob` に一致する編集が
発生した時点より前に、`must_read` のドキュメントが Read 済みかを検証する。
"""
from __future__ import annotations

import os
from typing import List, Optional

from ..globmatch import glob_match
from ..report import Finding, PASS, FAIL, SKIP
from ..transcript import ToolEvent, EDIT_TOOLS, READ_TOOLS


def _relpath(repo_root: str, abspath: Optional[str]) -> Optional[str]:
    if not abspath:
        return None
    ap = os.path.abspath(abspath)
    root = os.path.abspath(repo_root)
    if ap == root or ap.startswith(root + os.sep):
        return os.path.relpath(ap, root).replace("\\", "/")
    return None  # リポ外は対象外


def check_reads(repo_root: str, config: dict, events: List[ToolEvent]) -> List[Finding]:
    rules = (config.get("required_reads") or {}).get("rules") or []
    findings: List[Finding] = []

    # 出現順に並んだ (seq, relpath) の読み/編集列を作る。
    reads = [(e.seq, _relpath(repo_root, e.file_path))
             for e in events if e.name in READ_TOOLS]
    edits = [(e.seq, _relpath(repo_root, e.file_path))
             for e in events if e.name in EDIT_TOOLS]

    for rule in rules:
        rid = rule.get("id", "?")
        edit_glob = rule.get("when_edit_glob", "")
        must_read = rule.get("must_read") or []
        mode = (rule.get("match") or "all").lower()
        why = rule.get("why", "")

        matched_edits = [(seq, rp) for seq, rp in edits if rp and glob_match(edit_glob, rp)]
        if not matched_edits:
            findings.append(Finding(
                "reads", rid, SKIP,
                f"このセッションでは {edit_glob} への編集なし（ルール未発動）"))
            continue

        first_edit_seq = min(seq for seq, _ in matched_edits)
        reads_before = {rp for seq, rp in reads if rp is not None and seq < first_edit_seq}

        def was_read(pattern: str) -> bool:
            return any(glob_match(pattern, rp) for rp in reads_before)

        satisfied = [p for p in must_read if was_read(p)]
        missing = [p for p in must_read if not was_read(p)]

        ok = bool(satisfied) if mode == "any" else not missing
        edited_files = sorted({rp for _, rp in matched_edits})

        if ok:
            findings.append(Finding(
                "reads", rid, PASS,
                f"{edit_glob} 編集前に必須ドキュメント読了（match={mode}）",
                detail=f"編集: {', '.join(edited_files)}\n読了: {', '.join(sorted(satisfied))}"))
        else:
            need = "いずれか" if mode == "any" else "すべて"
            findings.append(Finding(
                "reads", rid, FAIL,
                f"{edit_glob} を編集したが必須ドキュメント({need})が未読",
                detail=(f"編集: {', '.join(edited_files)}\n"
                        f"未読: {', '.join(missing)}\n"
                        + (f"理由: {why}" if why else ""))))
    return findings
