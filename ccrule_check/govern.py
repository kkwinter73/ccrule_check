"""govern — 「変更/指定ファイル → それを統治するドキュメント＋読了状況」を機械的に出す。

/check-adr スラッシュコマンドの土台。準拠の良し悪し（LLM 判断）はコマンド側で行い、
ここでは決定論的な部分だけを担う:
  - 対象ファイルの特定（未コミット差分 or パス指定）
  - required_reads のマッピングで「どの ADR/設計書が統治するか」を引く
  - 統治ドキュメントを当該セッションで Read したか（latest transcript）

設計判断: 「読むべきドキュメント = そのファイルを統治するドキュメント」とみなし、
required_reads のマッピングを流用する（二重定義しない）。
"""
from __future__ import annotations

import os
import subprocess
from typing import List, Optional

from .globmatch import glob_match
from .transcript import latest_transcript, parse_tool_events, READ_TOOLS

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", "out",
             ".venv", "venv", "__pycache__", ".claude", ".serena"}


def _git(repo_root: str, *args: str):
    try:
        return subprocess.run(["git", "-C", repo_root, *args],
                              capture_output=True, text=True, timeout=20)
    except Exception:  # noqa: BLE001
        return None


def is_git_repo(repo_root: str) -> bool:
    r = _git(repo_root, "rev-parse", "--is-inside-work-tree")
    return bool(r and r.returncode == 0 and r.stdout.strip() == "true")


def changed_files(repo_root: str, base: str = "HEAD") -> List[str]:
    """base との差分（tracked）＋未追跡の新規ファイル。git でなければ空。"""
    if not is_git_repo(repo_root):
        return []
    files = set()
    r = _git(repo_root, "diff", "--name-only", base)
    if r and r.returncode == 0:
        files.update(x for x in r.stdout.splitlines() if x.strip())
    r2 = _git(repo_root, "ls-files", "--others", "--exclude-standard")
    if r2 and r2.returncode == 0:
        files.update(x for x in r2.stdout.splitlines() if x.strip())
    return sorted(files)


def _walk_files(repo_root: str) -> List[str]:
    out = []
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            out.append(os.path.relpath(os.path.join(root, f), repo_root).replace("\\", "/"))
    return out


def expand_paths(repo_root: str, paths: List[str], file_cache: List[str]) -> List[str]:
    """パス（ファイル/ディレクトリ/glob）を実ファイル一覧へ展開する。"""
    out = set()
    for p in paths:
        p = p.replace("\\", "/").lstrip("./").rstrip("/")
        ap = os.path.join(repo_root, p)
        if os.path.isfile(ap):
            out.add(p)
        elif os.path.isdir(ap):
            prefix = p + "/"
            out.update(rel for rel in file_cache if rel == p or rel.startswith(prefix))
        else:
            out.update(rel for rel in file_cache if glob_match(p, rel))
    return sorted(out)


def _resolve_doc_globs(repo_root: str, globs: List[str], file_cache: List[str]) -> List[str]:
    docs = set()
    for g in globs:
        if os.path.isfile(os.path.join(repo_root, g)):
            docs.add(g)
        else:
            docs.update(rel for rel in file_cache if glob_match(g, rel))
    return sorted(docs)


def _session_reads(repo_root: str) -> Optional[set]:
    """最新セッションで Read された repo 相対パス集合。記録が無ければ None。"""
    t = latest_transcript(repo_root)
    if not t:
        return None
    root = os.path.abspath(repo_root)
    reads = set()
    for e in parse_tool_events(t):
        if e.name in READ_TOOLS and e.file_path:
            ap = os.path.abspath(e.file_path)
            if ap == root or ap.startswith(root + os.sep):
                reads.add(os.path.relpath(ap, root).replace("\\", "/"))
    return reads


def compute_governance(repo_root: str, config: dict,
                       base: Optional[str] = None,
                       paths: Optional[List[str]] = None) -> dict:
    repo_root = os.path.abspath(repo_root)
    rules = (config.get("required_reads") or {}).get("rules") or []
    file_cache = _walk_files(repo_root)

    if paths:
        mode = "paths"
        targets = expand_paths(repo_root, paths, file_cache)
    else:
        mode = "diff"
        base = base or "HEAD"
        targets = changed_files(repo_root, base)

    reads = _session_reads(repo_root)

    target_entries, ungoverned = [], []
    gov_globs = set()
    for f in targets:
        matched = []
        for rule in rules:
            g = rule.get("when_edit_glob", "")
            if g and glob_match(g, f):
                docs = rule.get("must_read") or []
                matched.append({"rule_id": rule.get("id"), "docs_globs": docs,
                                "match": rule.get("match", "all"), "why": rule.get("why", "")})
                gov_globs.update(docs)
        if matched:
            target_entries.append({"file": f, "rules": matched})
        else:
            ungoverned.append(f)

    governing_docs = [
        {"path": d, "read_in_session": (None if reads is None else (d in reads))}
        for d in _resolve_doc_globs(repo_root, sorted(gov_globs), file_cache)
    ]

    return {
        "mode": mode,
        "base": base,
        "repo_root": repo_root,
        "is_git_repo": is_git_repo(repo_root),
        "targets": target_entries,
        "ungoverned": ungoverned,
        "governing_docs": governing_docs,
    }


def render_text(result: dict) -> str:
    lines = []
    lines.append(f"mode={result['mode']}"
                 + (f" base={result['base']}" if result['mode'] == 'diff' else "")
                 + f"  (git={'yes' if result['is_git_repo'] else 'no'})")
    if result["mode"] == "diff" and not result["is_git_repo"]:
        lines.append("  ※ git リポジトリではないため差分を取得できません。--paths で対象を指定してください。")
    lines.append("")
    lines.append("統治される変更ファイル → 参照すべきドキュメント:")
    if not result["targets"]:
        lines.append("  (該当なし)")
    for t in result["targets"]:
        ruleids = ", ".join(r["rule_id"] for r in t["rules"])
        lines.append(f"  • {t['file']}  [{ruleids}]")
    lines.append("")
    lines.append("統治ドキュメント（精読対象）と当該セッションでの読了状況:")
    if not result["governing_docs"]:
        lines.append("  (なし)")
    for d in result["governing_docs"]:
        rs = {True: "読了", False: "未読", None: "不明(記録なし)"}[d["read_in_session"]]
        lines.append(f"  • {d['path']}  — {rs}")
    if result["ungoverned"]:
        lines.append("")
        lines.append(f"統治ルール無しの変更（{len(result['ungoverned'])}件）:")
        for f in result["ungoverned"]:
            lines.append(f"  - {f}")
    return "\n".join(lines)
