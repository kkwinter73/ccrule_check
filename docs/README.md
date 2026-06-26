# docs — タスク別エントリポイント

迷ったらここ。「やりたいこと → 最初に読むファイル」(§3-2)。

| やりたいこと | 最初に読むファイル |
|---|---|
| チェッカーの全体像を知る | `dev-environment/ccrule-check.md` |
| 検査ルールを足す/直す | `../.claude/ccrule_check.json` → `dev-environment/ccrule-check.md` |
| 設計判断の "なぜ" を遡る | `adr/README.md` → 該当 ADR |
| チェッカー本体を実装する | `adr/README.md` → `design/ccrule-check-design.md` |
| ハーネスの考え方を知る | `dev-environment/harness.md` |

## ディレクトリ

- `adr/` … このリポに閉じた設計判断(ADR)。1決定=1ファイル。番号は不変の参照キー(§3-3)。
- `adr/README.md` … ADR 索引（決定の1文＋リンクだけに薄く保つ）＋採録基準・適用スコープ方針。
- `design/` … 設計の意図・契約・モジュール構成。
- `dev-environment/` … 人間向けのハーネス背景解説。
