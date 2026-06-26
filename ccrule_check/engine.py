"""検査の中核。CLI と GUI が共有する。"""
from __future__ import annotations

import os
from typing import List, Optional

from .config import load_config
from .report import Report, Finding, SKIP
from .checks.static import check_static
from .checks.reads import check_reads
from .checks.hooks_dynamic import check_hooks
from .transcript import latest_transcript, parse_tool_events

COMMANDS = ("audit", "static", "reads", "hooks")


def _run_reads(repo_root: str, config: dict, transcript: Optional[str]) -> List[Finding]:
    path = transcript or latest_transcript(repo_root)
    if not path:
        return [Finding("reads", "transcript", SKIP,
                        "対象 transcript が見つからない（セッション記録なし）")]
    if not os.path.isfile(path):
        return [Finding("reads", "transcript", SKIP, f"transcript 未存在: {path}")]
    events = parse_tool_events(path)
    findings = check_reads(repo_root, config, events)
    findings.insert(0, Finding(
        "reads", "transcript", SKIP,
        f"解析対象: {os.path.basename(path)}（tool呼び出し {len(events)} 件）"))
    return findings


def run_checks(command: str, repo_root: str,
               transcript: Optional[str] = None) -> Report:
    """command(audit/static/reads/hooks) を実行して Report を返す。"""
    repo_root = os.path.abspath(repo_root)
    config = load_config(repo_root)
    report = Report()

    if command in ("audit", "static"):
        for f in check_static(repo_root, config):
            report.add(f)
    if command in ("audit", "reads"):
        for f in _run_reads(repo_root, config, transcript):
            report.add(f)
    if command in ("audit", "hooks"):
        for f in check_hooks(repo_root, config):
            report.add(f)
    return report
