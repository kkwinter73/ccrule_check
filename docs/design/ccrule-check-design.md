# 設計: ccrule_check

> 「なぜ」は ADR に、「どう作るか」は本書に。設計判断の根拠は
> [ADR-001](../adr/ADR-001-tech-stack.md) / [ADR-002](../adr/ADR-002-reads-verification.md) /
> [ADR-003](../adr/ADR-003-guard-classification.md) を参照。

## 目的とスコープ

ハーネス基盤が「書いてあるだけ」で終わらず**実際に機能しているか**を機械的に検査する。
記事の原則「書いただけのルールは守られない」を、チェッカー側でも裏取りする。

検査するのは次の3観点で、それぞれ別レイヤーの事故を捉える。

| 検査 | 捉える事故 | 入力 | 根拠 ADR |
|------|-----------|------|----------|
| **static** | ガード未配線・最重要ルールの非インライン・テンプレ原本ドリフト | リポのファイル | — |
| **reads** | 読んで欲しいドキュメントが読まれずに実装された（弱点A） | セッション transcript | [ADR-002](../adr/ADR-002-reads-verification.md) |
| **hooks** | 配線済みガードが意図した型で効いていない（弱点C） | hook の実発火 | [ADR-003](../adr/ADR-003-guard-classification.md) |

## データフロー

```
.claude/ccrule_check.json ──(config.load_config: $comment除去)──┐
                                                                 ▼
  static : リポのファイル走査 ───────────────────────► checks/static.py ──┐
  reads  : ~/.claude/.../<session>.jsonl                                  │
             └─(transcript.parse_tool_events)─► ToolEvent[] ─► checks/reads.py ─┤─► Report
  hooks  : .claude/hooks/*.py を subprocess 実行                            │   (report.py)
             └─(hooks_dynamic.run_hook → classify)──────► checks/hooks_dynamic.py ┘
                                                                                  │
                                              cli.py が集約し text / --json で出力, fail があれば exit 1
```

## 各検査の設計

### static（静的監査・transcript 不要）
- `expected_hooks`: `.claude/settings.json`（無ければ `settings.local.json`）の `hooks[event]` を走査し、
  `command_contains` を含む hook が配線されているか。`matcher` 期待は**完全一致でなく包含**で見る
  （実 matcher が `Write|Edit|MultiEdit` のように広いのは可）。
- `inline_rules`: 指示ファイル本文を正規表現で検索し、最重要ルールがインライン化されているか（§4-2）。
- `template_sot`: `templates/` の原本と各リポの実体を**バイト比較**し、ドリフト（差分・未コピー）を検出（§7-1）。

### reads（読了検証・中核）— 詳細は [ADR-002](../adr/ADR-002-reads-verification.md)
- transcript の Read/Edit を**出現順**(`seq`)に並べる。
- `when_edit_glob` に一致する編集の**最初の seq** を境界に、それより前の Read 集合を作る。
- `must_read` を `match: any|all` で判定。一致編集が無ければ SKIP（未発動）。
- 誤判定は「未読寄り（安全側）」に倒す方針。

### hooks（動的検証）— 詳細は [ADR-003](../adr/ADR-003-guard-classification.md)
- hook に `input` を stdin で流し、`CLAUDE_PROJECT_DIR` と `cwd=repo_root` を本番同様に与えて実行。
- 出力を block / reminder / allow に分類（exit 2・`permissionDecision`・`additionalContext`）し、`expect` と突合。
- hook 未存在・実行失敗は環境差として SKIP（§5-4 原則6）。

## モジュール構成

```
ccrule_check/
  cli.py                   # audit/static/reads/hooks/gui/init サブコマンド、exit code
  engine.py                # run_checks(command, repo_root, transcript) — CLI/GUI 共有
  config.py                # .claude/ccrule_check.json 読み込み($comment除去)
  transcript.py            # JSONL 探索・tool_use 抽出・ToolEvent 正規化
  globmatch.py             # ** 対応の glob→正規表現 照合(lru_cache)
  report.py                # Finding / Report / text・json 整形
  gui.py                   # stdlib http.server の白黒 Web ダッシュボード(ADR-004)
  init.py                  # 対象リポへスターター一式を配置(ADR-004)
  _scaffold/               # init が配る原本(配布 SoT)
  checks/static.py         # expected_hooks / inline_rules / template_sot
  checks/reads.py          # 読了検証
  checks/hooks_dynamic.py  # run_hook + classify
```

CLI/GUI は表示層のみが異なり、判定は `engine.run_checks` に一本化（[ADR-004](../adr/ADR-004-gui-and-distribution.md)）。

## 検査結果のモデル（`report.py`）
- `Finding(check, rule_id, status, message, detail)`、`status ∈ {pass, fail, warn, skip}`。
- `Report.failed` が真（fail が1件でも）なら CLI は exit 1 を返す（CI 用）。
- `--json` で機械可読出力。

## 既知の限界（横断）
- **サブエージェントの Read は主 transcript に出ない** → reads は安全側（未読寄り）に倒れる（[ADR-002](../adr/ADR-002-reads-verification.md)）。
- **reads はローカル transcript 依存** → CI では static / hooks を回す。
- **transcript / hook プロトコルのスキーマ依存** → 変更点は `transcript.py` / `hooks_dynamic.classify` に集約済み。

## テスト方針
- stdlib `unittest`（[ADR-001](../adr/ADR-001-tech-stack.md)）。`python3 -m unittest discover -s tests`。
- reads は実ファイルを使わず `ToolEvent` 列を直接組み、pass/fail/skip・順序逆・any/all・境界を網羅。
- classify・globmatch・transcript 解析はそれぞれ独立に単体テスト。
