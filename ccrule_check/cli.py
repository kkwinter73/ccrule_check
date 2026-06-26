"""ccrule-check の CLI。

  ccrule-check audit            # static + reads + hooks を全部実行(既定)
  ccrule-check static           # 静的監査のみ
  ccrule-check reads            # 最新セッションの「読まれたか」検査
  ccrule-check hooks            # hook 動的検証のみ
  ccrule-check gui              # 白黒ミニマルのローカル Web ダッシュボード
  ccrule-check init             # 対象リポにスターター設定と共通部品を配置
  ccrule-check govern           # 変更/指定ファイル→統治ドキュメント＋読了状況(/check-adr の土台)

共通オプション:
  --repo-root PATH   検査/配置対象リポ(既定: カレント)
  --transcript PATH  reads 検査で使う transcript を明示指定(既定: 最新を自動選択)
  --json             結果を JSON で出力
  --no-color         色なし
gui:    --port N / --no-open
init:   --force（既存ファイルを上書き）
govern: --base REF（差分の比較先, 既定 HEAD） / --paths P...（差分でなく指定パスを対象）
終了コード: fail が1件でもあれば 1。
"""
from __future__ import annotations

import argparse
import os
import sys

from .engine import run_checks


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ccrule-check", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command",
                   choices=["audit", "static", "reads", "hooks", "gui", "init", "govern"],
                   nargs="?", default="audit")
    p.add_argument("--repo-root", default=".")
    p.add_argument("--transcript", default=None)
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-open", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--base", default=None)
    p.add_argument("--paths", nargs="+", default=None)
    args = p.parse_args(argv)

    if args.command == "gui":
        from .gui import serve_gui
        return serve_gui(args.repo_root, port=args.port, open_browser=not args.no_open)

    if args.command == "init":
        from .init import init_repo
        for line in init_repo(args.repo_root, force=args.force):
            print(line)
        return 0

    if args.command == "govern":
        from .config import load_config
        from .govern import compute_governance, render_text
        try:
            config = load_config(args.repo_root)
        except FileNotFoundError as e:
            print(f"エラー: {e}", file=sys.stderr)
            return 2
        result = compute_governance(args.repo_root, config,
                                    base=args.base, paths=args.paths)
        if args.json:
            import json
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(render_text(result))
        return 0

    try:
        report = run_checks(args.command, args.repo_root, args.transcript)
    except FileNotFoundError as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 2

    if args.json:
        print(report.to_json())
    else:
        color = not args.no_color and sys.stdout.isatty()
        print(report.to_text(color=color))
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
