"""`**` を含む glob を、リポ相対パスに対して照合する小さなヘルパ。

fnmatch は `**` を再帰展開しないため自前で正規表現に変換する。
  **  → スラッシュを含む任意（再帰）
  *   → スラッシュを含まない任意
  ?   → スラッシュ以外の1文字
"""
from __future__ import annotations

import re
from functools import lru_cache


@lru_cache(maxsize=512)
def _compile(pattern: str) -> "re.Pattern[str]":
    i, n = 0, len(pattern)
    out = ["^"]
    while i < n:
        c = pattern[i]
        if c == "*":
            if i + 1 < n and pattern[i + 1] == "*":
                out.append(".*")          # ** = 任意(スラッシュ含む)
                i += 2
                if i < n and pattern[i] == "/":
                    i += 1                # `**/` の後続スラッシュを吸収
                continue
            out.append("[^/]*")           # * = スラッシュ以外
        elif c == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(c))
        i += 1
    out.append("$")
    return re.compile("".join(out))


def glob_match(pattern: str, relpath: str) -> bool:
    relpath = relpath.replace("\\", "/").lstrip("./")
    return _compile(pattern).match(relpath) is not None
