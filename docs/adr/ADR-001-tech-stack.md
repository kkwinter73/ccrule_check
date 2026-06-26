# ADR-001: 技術スタック選定

## コンテキストと問題提起

ccrule_check は「ハーネス基盤が実際に機能しているか」を検査するツールである。検査対象は**任意の言語・任意の構成のリポ**（Go の BFF、Python のバックエンド、TypeScript のフロント等、医療AIプロジェクトはマルチリポ構成）であり、各リポの `.claude/` 配下に検査ルールを置いて回す。

このとき、チェッカー自身が重い前提（パッケージマネージャ、仮想環境、外部ライブラリのインストール）を要求すると、「ハーネスが機能しているか確かめるために、まずチェッカー用の環境構築が必要」という本末転倒が起きる。これはハーネスエンジニアリングの目的（人間の介入コスト＝環境構築・手戻りの削減）に真っ向から反する。

したがって、**どの開発端末・どの CI でも追加インストールなしに即実行できる**技術スタックを選定する必要がある。

## 決定要因

- 検査対象リポの言語に依存せず、単一の実行系だけで動くこと
- `git clone` 直後・CI の素の環境で、追加インストールなしに走ること（zero-dependency）
- 検査ロジック（特に reads 検証の順序判定）を単体テストで固められること
- 設定をコード変更なしに宣言的に追加・調整できること（[ADR-002](ADR-002-reads-verification.md) の検査ルールは頻繁に増える前提）
- 1〜3人の小規模チームで長期運用・改修できる素直な構成であること

## 決定結果

**Python 3.9+ を基盤とし、標準ライブラリのみで構成する（外部依存ゼロ）。**

### 言語・ランタイム: Python 3.9+（stdlib のみ）

- **根拠**: Claude Code が動く開発端末・CI には Python 3 がほぼ確実に存在する。`json` / `os` / `re` / `glob` / `subprocess` / `argparse` / `unittest` / `dataclasses` で必要な機能（JSON 解析・transcript 走査・hook 実行・CLI・テスト）がすべて賄える。下限を 3.9 に置いたのは、検査対象端末で確認できた最低バージョンが 3.9.6 だったため。
- **影響**: 3.10+ 構文（`X | Y` 型注釈、`match` 文）は使わない。型注釈は全モジュール冒頭の `from __future__ import annotations` で文字列化し、3.9 互換を保つ。

### 設定形式: JSON（`.claude/ccrule_check.json`）

- **根拠**: 検査対象端末に PyYAML が無いこと、`tomllib` が 3.11+ でしか使えないことを実測で確認済み（下記「不採用」参照）。JSON は stdlib `json` で確実に読める唯一の構造化フォーマット。可読性より zero-dependency を優先する。
- **影響**: JSON にコメントが書けない問題は、`$comment` および `$` 始まりキーを `config.py` で再帰的に除去することで回避する（設定中に `why` や背景メモを書ける）。

### glob 照合: 自前実装（`globmatch.py`）

- **根拠**: 検査ルールは `src/**` のような再帰 glob を多用するが、stdlib の `fnmatch` は `**` を再帰展開しない。外部の `pathspec` 等を入れると zero-dependency が崩れる。`**`=スラッシュ含む任意 / `*`=スラッシュ以外 / `?`=1文字、という最小仕様の glob→正規表現コンパイラを自前で持つ。
- **影響**: `globmatch.glob_match(pattern, relpath)` に照合を集約し、`lru_cache` でコンパイル結果を再利用する。

### CLI: argparse + setuptools entry point

- **根拠**: stdlib `argparse` でサブコマンド（audit / static / reads / hooks）と共通オプションを賄える。`click` / `typer` は外部依存になるため不採用。
- **影響**: `pyproject.toml` の `[project.scripts]` で `ccrule-check` を公開する。インストールしなくても `python3 -m ccrule_check.cli` で同じく動く（zero-dependency の担保）。

### テスト: unittest（stdlib）

- **根拠**: pytest も検査対象端末に無いことを確認済み。`unittest` なら `python3 -m unittest discover -s tests` で追加インストールなく回る。
- **影響**: reads 検証は実ファイルを使わず `ToolEvent` 列を直接組み立ててテストする（順序・any/all・境界を網羅）。

### 主要モジュール構成

| 用途 | 実装 | 標準ライブラリ |
|------|------|----------------|
| 設定読み込み（$comment除去） | `config.py` | `json`, `os` |
| transcript 走査・tool_use 抽出 | `transcript.py` | `json`, `glob`, `os`, `re`, `dataclasses` |
| `**` 対応 glob 照合 | `globmatch.py` | `re`, `functools.lru_cache` |
| 検査結果の表現・整形 | `report.py` | `json`, `dataclasses` |
| hook 動的実行 | `checks/hooks_dynamic.py` | `subprocess`, `sys` |
| CLI | `cli.py` | `argparse`, `sys` |

### 不採用の選択肢と根拠

| 選択肢 | 不採用理由 |
|--------|-----------|
| **PyYAML での YAML 設定** | 可読性は高いが検査対象端末に未インストール。zero-dependency が崩れ「チェッカーを動かすための環境構築」が発生する |
| **TOML 設定（tomllib）** | `tomllib` は 3.11+ のみ。下限 3.9 では使えず、`tomli` を入れると外部依存になる |
| **pytest** | 検査対象端末に未インストール。`unittest` で同等のことができる |
| **click / typer（CLI）** | 外部依存。`argparse` でサブコマンド構成は十分に書ける |
| **pathspec 等の glob ライブラリ** | 外部依存。最小仕様の自前実装で要件（`**`）を満たせる |
| **Go / Bash で実装** | Go はビルド成果物の配布・クロスコンパイルが要る。Bash は JSON 解析と順序判定（reads 検証）が脆く、テストも書きづらい。Python は「どこにでもある実行系＋構造化データ処理＋テスト容易」のバランスが最良 |

## 利点

- `git clone` 直後・素の CI 環境で、追加インストールなしに `python3 -m ccrule_check.cli audit` が走る
- 検査対象リポの言語に一切依存しない（transcript と `.claude/` を見るだけ）
- 検査ロジックが stdlib `unittest` で固められ、改修時のリグレッションを防げる
- 設定が宣言的（JSON）で、検査ルールの追加にコード変更が不要

## トレードオフ

- JSON はコメント不可・末尾カンマ不可で人手編集がやや窮屈。ただし `$comment` 除去で背景メモは書けるため実用上の支障は小さい
- glob を自前実装したぶん、複雑なパターン（文字クラス `[...]`、ブレース展開 `{a,b}`）は未対応。検査ルールで必要になった時点で `globmatch.py` を拡張する方針
- 型注釈を文字列化（`from __future__ import annotations`）しているため、実行時にアノテーションを参照する用途には一手間要る。本ツールではアノテーションを実行時参照しないため問題にならない

## 関連するADR

- [ADR-002: 読了検証の方式](ADR-002-reads-verification.md) — transcript ベースの reads 検証
- [ADR-003: ガード検査の型分類](ADR-003-guard-classification.md) — hook の block/reminder/allow 検証

## Claude Code ルール連携

- `.claude/ccrule_check.json` — 本ツールの検査ルール定義（static / required_reads / hook_tests）
- `.claude/rules/core.md` — 共通の禁止事項・調査原則

## 注記

- 下限バージョン 3.9 は検査端末（macOS, Python 3.9.6）の実測に基づく。より新しい環境が前提化できるなら上げてよいが、その判断は本 ADR の追補として記録すること
- PyYAML / tomllib / pytest の不在は設計時点（2026-06）の検査端末での実測。前提が変わったら「不採用の選択肢」を見直す
