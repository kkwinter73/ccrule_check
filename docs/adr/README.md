# ADR（Architecture Decision Record）索引

このリポに閉じた設計判断を ADR として記録する。1決定=1ファイル。番号は不変の参照キー。

## 索引（薄く保つ・§3-3）

各行は「決定の1文＋リンク」だけ。検証データ・実装手順は ADR 本文／設計書／コードに置き、ここには書かない。

| # | 決定（1文） | 状態 |
|---|------------|------|
| [ADR-001](ADR-001-tech-stack.md) | チェッカーは Python 3.9+ の標準ライブラリのみ・JSON 設定で構成し、外部依存をゼロにする | Accepted |
| [ADR-002](ADR-002-reads-verification.md) | 「読まれたか」は宣言ではなくセッション transcript の実 Read/Edit 履歴と順序で判定する | Accepted |
| [ADR-003](ADR-003-guard-classification.md) | hook は実発火させ、出力を block/reminder/allow に分類して期待挙動を検証する | Accepted |
| [ADR-004](ADR-004-gui-and-distribution.md) | GUI は stdlib http.server の白黒 Web ダッシュボード、配布は同梱 `_scaffold/` を原本に `init` で展開する | Accepted |
| [ADR-005](ADR-005-design-conformance-check.md) | 設計準拠チェックは govern(決定論)＋/check-adr(LLM判断)に分担し、助言として出す（ゲートにしない） | Accepted |

## 採録基準

ADR に載せるのは「コードを読んでも復元できない、横断的／"あえてやらない" 判断」だけ（§3-3）。
スキーマやコードを見れば分かる事実（列追加・エンドポイント追加・依存バージョン上げ）は載せない。

## 適用スコープ方針

- ADR は**理想像**を記す。既存コードへの即時・全面適用を強制するものではない。
- 新規・変更箇所は ADR に沿わせる。既存箇所の作り直しは、別途リファクタとして判断する。
- ADR 間に矛盾が生じたら、古い ADR に「Superseded by ADR-NNN」を追記し、決定を一本化する。
