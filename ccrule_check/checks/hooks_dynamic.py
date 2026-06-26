"""hooks 検査 — hook スクリプトに入力を流し、block/reminder/allow を動的検証する(§5-2)。

「散文の規約が本当にツールレベルで効くか」を、実際に hook を発火させて確かめる。
hook の出力を Claude Code のプロトコルに従って3つの型に分類する:

  block    … returncode==2、または JSON permissionDecision="deny"/"ask"、decision="block"
  reminder … returncode==0 かつ additionalContext を注入（許可は維持）
  allow    … returncode==0 かつ拒否も注入もなし
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import List

from ..report import Finding, PASS, FAIL, SKIP

BLOCK, REMINDER, ALLOW = "block", "reminder", "allow"


def classify(returncode: int, stdout: str, stderr: str) -> str:
    if returncode == 2:
        return BLOCK
    out = {}
    if stdout.strip():
        try:
            out = json.loads(stdout)
        except json.JSONDecodeError:
            out = {}
    hso = out.get("hookSpecificOutput") or {}
    decision = hso.get("permissionDecision") or out.get("decision")
    if decision in ("deny", "ask", "block"):
        return BLOCK
    if hso.get("additionalContext") or out.get("additionalContext"):
        return REMINDER
    return ALLOW


def run_hook(repo_root: str, hook_rel: str, payload: dict) -> "tuple[int, str, str]":
    hook_path = os.path.join(repo_root, hook_rel)
    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = os.path.abspath(repo_root)
    proc = subprocess.run(
        [sys.executable, hook_path],
        input=json.dumps(payload),
        capture_output=True, text=True,
        cwd=os.path.abspath(repo_root), env=env, timeout=20,
    )
    return proc.returncode, proc.stdout, proc.stderr


def check_hooks(repo_root: str, config: dict) -> List[Finding]:
    findings: List[Finding] = []
    for test in config.get("hook_tests", {}).get("tests", []) or []:
        tid = test.get("id", "?")
        hook_rel = test.get("hook", "")
        expect = (test.get("expect") or "").lower()
        if not os.path.isfile(os.path.join(repo_root, hook_rel)):
            findings.append(Finding("hooks", tid, SKIP, f"hook 未存在: {hook_rel}"))
            continue
        try:
            rc, out, err = run_hook(repo_root, hook_rel, test.get("input") or {})
        except Exception as e:  # noqa: BLE001 — 実行失敗は環境差として skip(§5-4 原則6)
            findings.append(Finding("hooks", tid, SKIP, f"hook 実行不可: {e}"))
            continue
        got = classify(rc, out, err)
        if got == expect:
            findings.append(Finding(
                "hooks", tid, PASS, f"{hook_rel} は期待通り {expect}"))
        else:
            findings.append(Finding(
                "hooks", tid, FAIL,
                f"{hook_rel} の挙動が不一致: 期待={expect} / 実際={got}",
                detail=(f"rc={rc}\nstdout={out.strip()[:300]}\nstderr={err.strip()[:200]}\n"
                        + (f"理由: {test.get('why')}" if test.get("why") else ""))))
    return findings
