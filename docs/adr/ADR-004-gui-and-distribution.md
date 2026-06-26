# ADR-004: GUI と配布方式

## コンテキストと問題提起

ccrule_check の利用を 2 点で広げたい。

1. **可視性**: CLI のテキスト出力だけでなく、白黒ミニマルな GUI で結果を一覧・再実行したい。
2. **横展開**: 他プロジェクトへの導入を 1 コマンド化したい（`ccrule-check init`）。検査エンジン自体は `--repo-root` で既に任意リポに対して動くが、各リポに `.claude/ccrule_check.json` と共通 hook を置く初期作業が残っていた。

いずれも [ADR-001](ADR-001-tech-stack.md) の **zero-dependency** 方針を崩さずに実現する必要がある。GUI フレームワーク（Electron, Tauri, React）や npm を持ち込むと、「チェッカーを動かすための環境構築」が発生し本末転倒になる。

## 決定要因

- 追加インストールなし（stdlib のみ）で GUI が起動すること
- 白黒・余白・細罫線・等幅という美意識を素直に表現できること（CSS の自由度）
- GUI と CLI が**同一の検査ロジック**を共有し、二重実装にならないこと
- `init` が **pip インストール後**でも動くこと（原本ファイルがパッケージに同梱されること）
- 原本の置き場所が一意で、ドリフト検査で守られること（§7-1）

## 決定結果

### GUI: stdlib `http.server` によるローカル Web ダッシュボード

- **根拠**: `http.server.ThreadingHTTPServer` でローカルに 1 プロセス立て、ブラウザで開く。HTML/CSS/JS は単一ページに埋め込む。CSS により白黒ミニマル（black on white・hairline・monospace）が最小コストで実現でき、再実行・コマンド切替・detail 展開などのインタラクションも JS で素直に書ける。tkinter（質感の作り込みが要る）・Electron 等（重い外部依存）を退ける。
- **影響**: `gui.py` が `GET /`(ページ) と `GET /api/audit?command=...`(JSON) の 2 経路だけを提供。`127.0.0.1` 固定でバインドし、外部公開しない。`ccrule-check gui [--port N] [--no-open]` で起動。

### 検査ロジックの共有: `engine.run_checks`

- **根拠**: CLI（`cli.py`）と GUI（`gui.py`）が同じ `engine.run_checks(command, repo_root, transcript)` を呼ぶ。表示層（テキスト / JSON / HTML）だけが異なり、判定は一箇所。
- **影響**: 検査の追加・修正は `engine` と `checks/` だけに入り、両 UI に自動で反映される。

### 配布: パッケージ同梱の `_scaffold/` を原本にする

- **根拠**: `init` が配るスターター設定・共通 hook を `ccrule_check/_scaffold/` に実ファイルとして同梱し、`package-data` でホイールに含める。これにより pip インストール後も `os.path.dirname(__file__)/_scaffold` から確実に読める。リポ外の `templates/` をパッケージに含めるのは setuptools の取り回しが悪く、原本が二重化するため廃止した。
- **影響**: 原本は `_scaffold/` の 1 か所（配布 SoT）。本リポ自身の `.claude/` は `_scaffold/.claude` を原本とするドリフト検査（`template_sot.source = ccrule_check/_scaffold/.claude`）で守る。

### init の配置方針: 実体と原本の二重配置

- **根拠**: `init` は対象リポの `.claude/` に hook/rule の**実体**を置くと同時に、`.claude/_origin/` に**原本**を置く。スターター設定の `template_sot.source` は `.claude/_origin` を指す。これにより、init 直後から「原本 vs 実体」のドリフト検査が成立する。
- **影響**: 既存ファイルは上書きしない（`--force` で上書き）。settings.json の hook 配線と CLAUDE.md 作成は利用者に委ねる（init 末尾に手順を表示）。したがって init 直後の `audit` は expected_hooks / inline_rules が FAIL になり、セットアップ手順を促す（意図した挙動）。

## 利点

- 追加インストールゼロで GUI が立ち上がる（`python3 -m ccrule_check.cli gui` でも可）
- 白黒ミニマルの見た目を CSS で完全に制御できる
- CLI / GUI が同一ロジックで、結果が一致する
- `ccrule-check init` で他プロジェクトへ 1 コマンド導入。導入直後からドリフト検査が効く

## トレードオフ

- Web GUI はブラウザを要する（ヘッドレス環境では `--no-open` でURLだけ出す）。デスクトップ常駐アプリではない
- `_scaffold/` と本リポの `.claude/` で hook の実体が二重に存在する。ただし両者は `template_sot` ドリフト検査（audit）で一致が保証される
- init 直後の audit は意図的に FAIL を含む（未配線・CLAUDE.md 未作成）。これは「セットアップ未完了」を可視化する設計だが、初見では驚きうるため手順表示で補う

## 不採用の選択肢と根拠

| 選択肢 | 不採用理由 |
|--------|-----------|
| **Electron / Tauri / React** | 重い外部依存・ビルド系。zero-dependency を破壊する |
| **tkinter デスクトップ** | stdlib で依存は増えないが、白黒オシャレな質感の作り込みコストが高く、余白・タイポの自由度が CSS に劣る |
| **単発 HTML レポート出力のみ** | 共有は楽だがインタラクション（再実行・コマンド切替）が持てない。将来 `--html` 出力を足す余地は残す |
| **templates/ をパッケージ同梱** | リポ外ディレクトリの package-data 化は取り回しが悪い。原本が二重化する |

## 関連するADR

- [ADR-001: 技術スタック選定](ADR-001-tech-stack.md) — zero-dependency 方針の継続
- [ADR-002: 読了検証の方式](ADR-002-reads-verification.md) / [ADR-003: ガード検査の型分類](ADR-003-guard-classification.md) — GUI が表示する検査の中身

## Claude Code ルール連携

- `.claude/ccrule_check.json` の `template_sot` — init が置く `.claude/_origin` を原本に、実体とのドリフトを検査
- `ccrule_check/_scaffold/` — 配布 SoT（init が配るスターター一式の原本）

## 注記

- GUI は `127.0.0.1` 固定でローカル専用。外部からアクセスさせる用途は想定しない
- `--html` 静的レポート出力は将来の拡張候補として保留（本 ADR の不採用枠に記録）
