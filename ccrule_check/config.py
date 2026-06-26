"""設定(.claude/ccrule_check.json)の読み込み。"""
from __future__ import annotations

import json
import os
from typing import Any

CONFIG_RELPATH = os.path.join(".claude", "ccrule_check.json")


def _strip_comments(obj: Any) -> Any:
    """$comment / "$..." 始まりのキーを再帰的に除去する(JSON にコメントを書くため)。"""
    if isinstance(obj, dict):
        return {k: _strip_comments(v) for k, v in obj.items() if not k.startswith("$")}
    if isinstance(obj, list):
        return [_strip_comments(v) for v in obj]
    return obj


def find_config(repo_root: str) -> str:
    path = os.path.join(repo_root, CONFIG_RELPATH)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"設定が見つかりません: {path}")
    return path


def load_config(repo_root: str) -> dict:
    with open(find_config(repo_root), encoding="utf-8") as f:
        raw = json.load(f)
    return _strip_comments(raw)
