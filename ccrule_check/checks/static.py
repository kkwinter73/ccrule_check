"""static 検査 — リポを静的に監査する(transcript 不要)。

  expected_hooks  … hook が settings.json に配線されているか(§5-1)
  inline_rules    … 最重要ルールが指示ファイル本文へインライン化されているか(§4-2)
  template_sot    … templates/ の原本と各リポの実体がドリフトしていないか(§7-1)
"""
from __future__ import annotations

import json
import os
import re
from typing import List

from ..globmatch import glob_match
from ..report import Finding, PASS, FAIL, WARN, SKIP


def _load_settings(repo_root: str) -> dict:
    for name in ("settings.json", "settings.local.json"):
        p = os.path.join(repo_root, ".claude", name)
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
    return {}


def _hook_commands(settings: dict, event: str) -> List[str]:
    cmds = []
    for entry in (settings.get("hooks") or {}).get(event, []) or []:
        for h in entry.get("hooks", []) or []:
            c = h.get("command")
            if isinstance(c, str):
                cmds.append((entry.get("matcher", ""), c))
    return cmds


def check_expected_hooks(repo_root: str, config: dict) -> List[Finding]:
    findings: List[Finding] = []
    settings = _load_settings(repo_root)
    for spec in config.get("static", {}).get("expected_hooks", []) or []:
        rid = spec.get("id", "?")
        event = spec.get("event", "PreToolUse")
        needle = spec.get("command_contains", "")
        want_matcher = spec.get("matcher")
        cmds = _hook_commands(settings, event)
        hit = [(m, c) for m, c in cmds if needle in c]
        if not hit:
            findings.append(Finding(
                "static", rid, FAIL,
                f"{event} に '{needle}' を含む hook が未配線",
                detail=spec.get("why", "")))
            continue
        # 配線あり。matcher 期待があれば照合して warn。
        # 完全一致ではなく「期待した各ツールが実 matcher に含まれるか」で見る
        # (実 matcher が Write|Edit|MultiEdit のように広い分には問題ない)。
        want_tokens = [t for t in (want_matcher or "").split("|") if t]
        covered = want_matcher is None or any(
            all(tok in m for tok in want_tokens) for m, _ in hit)
        if not covered:
            findings.append(Finding(
                "static", rid, WARN,
                f"{event} に '{needle}' は配線済みだが matcher が期待を満たさない",
                detail=f"期待: {want_matcher} を含むこと / 実際: {', '.join(m for m,_ in hit)}"))
        else:
            findings.append(Finding(
                "static", rid, PASS, f"{event} に '{needle}' が配線済み"))
    return findings


def check_inline_rules(repo_root: str, config: dict) -> List[Finding]:
    findings: List[Finding] = []
    for spec in config.get("static", {}).get("inline_rules", []) or []:
        rid = spec.get("id", "?")
        rel = spec.get("file", "CLAUDE.md")
        pattern = spec.get("must_contain_regex", "")
        path = os.path.join(repo_root, rel)
        if not os.path.isfile(path):
            findings.append(Finding(
                "static", rid, FAIL, f"{rel} が存在しない", detail=spec.get("why", "")))
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if re.search(pattern, text):
            findings.append(Finding(
                "static", rid, PASS, f"{rel} に必須ルールがインライン化済み"))
        else:
            findings.append(Finding(
                "static", rid, FAIL,
                f"{rel} に必須ルール(/{pattern}/)が見当たらない",
                detail=spec.get("why", "")))
    return findings


def check_template_sot(repo_root: str, config: dict) -> List[Finding]:
    findings: List[Finding] = []
    for spec in config.get("static", {}).get("template_sot", []) or []:
        rid = spec.get("id", "?")
        src = os.path.join(repo_root, spec.get("source", ""))
        tgt = os.path.join(repo_root, spec.get("target", ""))
        globs = spec.get("include_globs") or ["**/*"]
        if not os.path.isdir(src):
            findings.append(Finding(
                "static", rid, SKIP, f"原本ディレクトリ未存在: {spec.get('source')}"))
            continue

        drift: List[str] = []
        checked = 0
        for root, _, files in os.walk(src):
            for fn in files:
                abspath = os.path.join(root, fn)
                rel = os.path.relpath(abspath, src).replace("\\", "/")
                if not any(glob_match(g, rel) for g in globs):
                    continue
                checked += 1
                tgt_file = os.path.join(tgt, rel)
                if not os.path.isfile(tgt_file):
                    drift.append(f"未コピー: {rel}")
                    continue
                with open(abspath, "rb") as a, open(tgt_file, "rb") as b:
                    if a.read() != b.read():
                        drift.append(f"差分: {rel}")
        if checked == 0:
            findings.append(Finding(
                "static", rid, SKIP, f"対象ファイルなし({spec.get('source')})"))
        elif drift:
            findings.append(Finding(
                "static", rid, FAIL,
                f"原本と実体にドリフト ({len(drift)}件)",
                detail="\n".join(drift) + ("\n" + spec.get("why", "") if spec.get("why") else "")))
        else:
            findings.append(Finding(
                "static", rid, PASS, f"原本と実体が一致 ({checked}ファイル)"))
    return findings


def check_static(repo_root: str, config: dict) -> List[Finding]:
    return (check_expected_hooks(repo_root, config)
            + check_inline_rules(repo_root, config)
            + check_template_sot(repo_root, config))
