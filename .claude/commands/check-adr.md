---
description: 差分(または指定パス)がADR/設計書に準拠しているかを判定し、読了状況と併せてレポートする
argument-hint: "[git-ref | path ...]  省略時は未コミット差分"
allowed-tools: Bash(ccrule-check:*), Bash(git:*), Read, Glob
---
あなたは設計準拠レビュアです。差分や実装が ADR/設計書に**則っているか**を判定し、
あわせて**それらが読まれた上で実装されたか**をレポートします。これは助言であり、
ゲート（合否）ではありません。確実でない指摘は断定せず「要確認」に倒してください。

## 手順

1. 対象を特定する。引数 `$ARGUMENTS` に応じて 1 回だけ実行:
   - 空 → 未コミット差分: `ccrule-check govern --json`
   - 既存のパス/ディレクトリらしい → `ccrule-check govern --paths $ARGUMENTS --json`
   - git ref らしい(例 `main`) → `ccrule-check govern --base $ARGUMENTS --json`
   判別が曖昧なら未コミット差分を既定にする。

2. 出力 JSON の `governing_docs[].path` を **Read で精読**する（統治するADR/設計書）。
   `is_git_repo=false` かつ差分モードなら、その旨を伝え `--paths` の指定を促して終了。

3. 各 `targets[]` について、実際の内容を確認して準拠を判定する:
   - 差分モード: `git diff -- <file>`（新規は `git diff --no-index /dev/null <file>` か Read）
   - パスモード: `Read <file>`
   統治ドキュメントの**決定・制約**（レイヤー責務・命名規約・契約/スキーマ・"あえてやらない"判断）に
   照らし、逸脱がないかを見る。

4. レポートを出力する:
   - **準拠サマリ**: ファイルごとに `✓ 準拠 / △ 要確認 / ✗ 逸脱の疑い` と、根拠（どのADRのどの記述に対してか）を1〜2行。
   - **読了状況**: `governing_docs[].read_in_session` を見て、統治ドキュメントが当該セッションで読まれていたか。
     未読(false)が混ざる場合は「ドキュメントを読まずに実装された可能性」を注記（`read_in_session=null` は記録なしで判定不能）。
   - **ungoverned**: 統治ルールの無い変更ファイルを一覧（レビュー対象外として明示）。

5. 結果を `.claude/ccrule-review.json` に保存する（GUI の check-adr タブで閲覧可能にするため）。
   スキーマ:
   ```json
   {
     "generated_at": "YYYY-MM-DD",
     "command": "/check-adr <引数>",
     "findings": [
       {"file": "<相対パス>", "status": "pass|warn|fail",
        "message": "<1行サマリ: 準拠/要確認/逸脱の疑い ＋要点>", "detail": "<根拠(どのADRのどの記述か)>"}
     ]
   }
   ```
   status の対応: 準拠=pass / 要確認=warn / 逸脱の疑い=fail。

## 原則
- 断定しない。設計準拠は機械では測れないため、根拠を示しつつ最終判断は人間に委ねる。
- ADR に書かれていない事柄を勝手な規範で減点しない。判断の拠り所は必ず読んだドキュメント。
