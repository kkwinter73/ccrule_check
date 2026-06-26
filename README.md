# ccrule_check

**ハーネス基盤が「書いてあるだけ」で終わらず、実際に機能しているかを検査するツール。**
あわせて、検査対象となる最小のハーネス基盤一式（指示ファイル・hook・docs・テンプレ）を同梱する。

> 背景となる設計思想は [`docs/dev-environment/harness.md`](docs/dev-environment/harness.md) を参照。

## できること

| 検査 | 確かめること |
|---|---|
| **reads**（中核） | 実装したとき、**読んで欲しいドキュメント/ルールが実際に読まれたか**をセッション記録から検証 |
| **static** | hook が配線されているか・最重要ルールがインライン化されているか・テンプレ原本とのドリフト |
| **hooks** | hook を実際に発火させ、期待通り block / reminder / allow するか |
| **/check-adr** | 差分（または指定パス）が **ADR/設計書に則っているか** を判定し、読了状況と併せてレポート（助言, [ADR-005](docs/adr/ADR-005-design-conformance-check.md)） |

## クイックスタート
```bash
pip install -e .
ccrule-check audit          # 全検査
ccrule-check reads          # 最新セッションで「読まれたか」だけ
ccrule-check gui            # 白黒ミニマルのローカル Web ダッシュボード
```

依存ゼロ（stdlib のみ）。`python3 -m ccrule_check.cli audit` でも動く。

## 他プロジェクトで使う
検査エンジンは汎用。任意のリポを `--repo-root` で監査できる（そのリポの `.claude/ccrule_check.json` を読む）。
新規導入は 1 コマンド：
```bash
ccrule-check init --repo-root /path/to/other-project   # 設定+共通hook一式を配置
# → 表示される手順で settings.json に hook を配線し、ルールを調整
ccrule-check audit --repo-root /path/to/other-project
```

## 構成
```
CLAUDE.md                     自己完結の指示ファイル（最重要ルールをインライン）
.claude/
  settings.json               hook 配線
  hooks/                      scope_guard(block) / memory_guard(reminder)
  rules/core.md               共通ルール
  ccrule_check.json           ★検査ルール定義
ccrule_check/                 チェッカー本体(Python)
  cli.py engine.py            CLI と共有エンジン
  gui.py                      stdlib http.server の白黒 Web ダッシュボード
  init.py _scaffold/          init が配るスターター一式の原本(配布 SoT)
docs/                         adr / design / dev-environment / タスク別表
tests/                        unittest（依存ゼロ）
```

## 開発
```bash
python3 -m unittest discover -s tests
```
詳しい使い方・ルールの足し方は [`docs/dev-environment/ccrule-check.md`](docs/dev-environment/ccrule-check.md)。
