# ADR-003: ガード検査の型分類（block / reminder / allow）

## コンテキストと問題提起

散文の規約には「実効経路」がない（弱点C）。「main に直接コミットしない」「担当外リポを触らない」とドキュメントに書いても、物理的に止める仕組みがなければ事故は再発する。これを埋めるのが PreToolUse 等の hook（ガード）である。

ただしガードには性質の異なる3つの「止め方の型」があり（§5-2）、取り違えると逆効果になる。

- **block 型**: 条件に当たれば拒否する。違反を機械的に確実判定でき、見逃しが事故になるときに使う。
- **reminder 型**: 止めずに注意文を文脈へ注入する。違反かどうか機械判定できないときに使う。正規用途を殺さない。
- **allow 型**: 通常は止められる操作を条件付きで先回り許可する。見逃しても確認プロンプトに倒れるので無害。

ccrule_check は「規約が**本当にツールレベルで効いているか**」を検証する。したがって、各 hook が**意図した型どおりに振る舞っているか**（block すべきものを block し、reminder すべきものを止めずに注意だけ出すか）を動的に確かめる必要がある。

問題は、Claude Code の hook は終了コード・標準出力 JSON・追加コンテキストなど複数の手段で結果を返すため、出力をどう観測して3型に分類するかを決めねばならない点である。

## 決定要因

- hook を**実際に発火させて**観測すること（設定の有無だけでなく挙動を確かめる）
- Claude Code の hook プロトコルに忠実に、block / reminder / allow を一意に分類できること
- 期待挙動を検査ルールに**宣言的に**書けること（hook ごとに `expect` を指定）
- hook が実行できない環境差（権限・インタプリタ不在）では FAIL ではなく SKIP に倒すこと（§5-4 原則6）

## 決定結果

**hook スクリプトに入力 JSON を stdin で流して実行し、終了コードと標準出力を Claude Code のプロトコルに従って3型へ分類し、検査ルールの `expect` と突き合わせる。**

### 分類規則（`checks/hooks_dynamic.py` の `classify`）

| 判定 | 条件 |
|------|------|
| **block** | 終了コード `2` / 標準出力 JSON の `hookSpecificOutput.permissionDecision` が `deny`・`ask` / トップレベル `decision: "block"` |
| **reminder** | 終了コード `0` かつ `hookSpecificOutput.additionalContext`（または `additionalContext`）が非空（拒否は伴わない） |
| **allow** | 終了コード `0` かつ拒否も注入もなし（`permissionDecision: "allow"` 明示・出力なし・解析不能な出力を含む） |

- **根拠**: この3条件は Claude Code の PreToolUse hook の返し方を網羅し、互いに排他である。判定順序は block → reminder → allow とし、拒否を最優先に見る。
- **影響**: `classify(returncode, stdout, stderr)` に分類を集約。標準出力が JSON として壊れていても `allow` に倒す（安全側：注意・拒否の意図が読めなければ素通り扱い）。

### 実行方式（`run_hook`）

- **根拠**: 検査時も本番と同じ条件で動かすため、`CLAUDE_PROJECT_DIR` を設定し `cwd=repo_root` で hook を起動する。これにより scope_guard が `cwd` 起点で相対パスを解決する挙動を忠実に再現できる。
- **影響**: 検査ルール `hook_tests` に `hook`（パス）・`input`（stdin に流す JSON）・`expect`（block/reminder/allow）を書く。同梱の scope_guard / memory_guard に対し、担当外パス→block、担当内→allow、個人メモリへの恒久知識→reminder の3ケースを検証する。

### 環境差は SKIP に倒す

- **根拠**: hook ファイルが無い・実行に失敗するのは「規約違反」ではなく環境差。FAIL にすると無意味な赤が出て、§8 原則「効かないガードは作らない」に反する観測ノイズになる。
- **影響**: hook 未存在・実行例外はいずれも SKIP として報告する。

## 利点

- 「ガードが配線されている」（静的）にとどまらず、「配線されたガードが意図した型で**実際に効く**」ことまで保証できる
- block/reminder/allow の取り違え（例: 判定不能なものを誤って block にして正規用途を殺す）を、検査ルールの `expect` で検知できる
- 期待挙動が宣言的に残るため、hook を改修したときのリグレッションを `ccrule-check hooks` で固定できる

## トレードオフと既知の限界

- 分類は Claude Code の hook プロトコルに依存する。プロトコルが変わると `classify` の更新が要る（依存箇所を1関数に集約してあるため影響は局所）
- stdin 入力で発火させるため、hook が外部状態（実在ファイル・環境変数）に依存すると検査用の入力だけでは再現しきれない場合がある。検査しやすい hook（入力＝構造化データだけで判定が閉じる設計）が望ましい、という設計圧にもなっている

## 不採用の選択肢と根拠

| 選択肢 | 不採用理由 |
|--------|-----------|
| **終了コードだけで判定** | reminder（exit 0＋注入）と allow（exit 0）を区別できない。型検証の肝が抜ける |
| **stderr のテキストをヒューリスティック解析** | 文面依存で脆い。プロトコル準拠の JSON / 終了コードで一意に分類できるなら、そちらを使うべき |
| **静的に hook の中身を読んで型を推定** | 実行時の振る舞いを保証しない。「書いてあること」と「効くこと」を区別する本ツールの趣旨に反する |

## 関連するADR

- [ADR-002: 読了検証の方式](ADR-002-reads-verification.md) — 静的に防げない「読了」は transcript で、規約は hook で、と棲み分ける
- [ADR-001: 技術スタック選定](ADR-001-tech-stack.md) — subprocess での hook 実行の前提

## Claude Code ルール連携

- `.claude/settings.json` — hook の配線（static 検査が配線有無を、本 ADR の hooks 検査が挙動を見る）
- `.claude/hooks/scope_guard.py`（block 型）・`memory_guard.py`（reminder 型） — 検証対象の同梱実装
- `.claude/ccrule_check.json` の `hook_tests` — 期待挙動の宣言場所

## 注記

- 分類規則は実セッションでの hook プロトコル実測（2026-06）に基づく。`permissionDecision` の取りうる値（allow/deny/ask）や `additionalContext` の扱いが変わった場合は本 ADR を追補すること
