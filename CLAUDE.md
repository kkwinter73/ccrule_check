# ccrule_check — 作業指示（自己完結）

> このリポは「ハーネス基盤が実際に機能しているかを検査するツール」と、その検査対象となる最小の基盤一式を持つ。
> 横断ルールの背景は `docs/dev-environment/harness.md` を参照（ただし最重要の禁止事項は下に**インライン**してある）。

## 最重要ルール（インライン必須・§4-2）

- **横断・恒久の知識を個人メモリに保存しない。** 共有SoT（`docs/adr/` や設計書）へ書く。
- **1セッション = 1担当リポ。** 担当外パスへは書き込まない（`scope_guard` が物理的に止める）。必要なら Issue を立てて引き継ぐ。
- main へ直接コミットしない。「進めて」は実装承認とは限らない（§6-3）。

## タスク種別 → 参照すべきドキュメント（§4-1）

| やること | まず読む |
|---|---|
| チェッカーの検査ロジックを直す | `docs/adr/README.md` → 該当 ADR → `docs/design/ccrule-check-design.md` |
| 検査ルールを足す | `.claude/ccrule_check.json` |
| 設計判断の "なぜ" | `docs/adr/README.md` → 該当 ADR |
| ハーネスの考え方 | `docs/dev-environment/harness.md` |

## このリポの使い方

```bash
pip install -e .            # ccrule-check コマンドを入れる
ccrule-check audit          # static + reads + hooks を全実行
ccrule-check reads          # 最新セッションで「読まれたか」だけ検査
ccrule-check gui            # 白黒ミニマルのローカル Web ダッシュボード
ccrule-check init --repo-root <他プロジェクト>   # 他リポへ導入
```
