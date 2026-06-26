# ccrule-check の使い方

## インストール
```bash
pip install -e .          # ccrule-check コマンドが入る
# もしくは依存ゼロなので直接:
python3 -m ccrule_check.cli audit
```

## コマンド
| コマンド | 内容 |
|---|---|
| `ccrule-check audit` | static + reads + hooks を全実行（既定） |
| `ccrule-check static` | hook配線・インラインルール・テンプレドリフトのみ |
| `ccrule-check reads` | 最新セッションで「読まれたか」を検査 |
| `ccrule-check hooks` | hook の block/reminder/allow を動的検証 |
| `ccrule-check gui` | 白黒ミニマルのローカル Web ダッシュボード（[ADR-004](../adr/ADR-004-gui-and-distribution.md)） |
| `ccrule-check init` | 対象リポにスターター設定と共通 hook を配置 |
| `ccrule-check govern` | 変更/指定ファイル → 統治ドキュメント＋読了状況（`/check-adr` の土台, [ADR-005](../adr/ADR-005-design-conformance-check.md)） |

オプション: `--repo-root PATH` / `--transcript PATH` / `--json` / `--no-color`。
gui: `--port N`（既定 8765）/ `--no-open`。 init: `--force`（既存を上書き）。
govern: `--base REF`（差分の比較先, 既定 HEAD）/ `--paths P...`（差分でなく指定パスを対象）。
終了コード: fail が1件でもあれば 1（CI で使える）。

## 設計準拠チェック `/check-adr`（[ADR-005](../adr/ADR-005-design-conformance-check.md)）
差分（または指定パス）が ADR/設計書に**則っているか**を判定し、**読まれた上で実装されたか**も併せて
レポートする（助言。ゲートにはしない）。`init` が `.claude/commands/check-adr.md` を配布する。
```
/check-adr            # 未コミット差分を統治ドキュメントに照らして準拠レビュー
/check-adr core/src   # 既存実装を対象にする（差分でなくパス指定）
/check-adr main       # main との差分を対象にする（git ref 指定）
```
仕組み: `/check-adr` が `ccrule-check govern --json` で「対象ファイル→統治ドキュメント＋読了状況」を取得し、
統治ドキュメントを精読した上で、各ファイルの準拠を `✓準拠 / △要確認 / ✗逸脱の疑い` ＋根拠で出す。
準拠の良し悪しの判断は LLM、対象の特定と読了は `govern`（決定論）が担う分担。

結果は `.claude/ccrule-review.json`（生成物・gitignore）にも保存され、`ccrule-check gui` の
**check-adr タブ**で監査と同じ白黒画面から閲覧できる（準拠=pass / 要確認=warn / 逸脱の疑い=fail）。

## 他プロジェクトへの導入
```bash
ccrule-check init --repo-root /path/to/project   # .claude/{ccrule_check.json, hooks, rules, _origin} を配置
```
配るスターター一式の原本はパッケージ同梱の `ccrule_check/_scaffold/`（配布 SoT）。
init は既存ファイルを上書きしない。配置後、表示される手順で `settings.json` に hook を配線する。

## GUI
```bash
ccrule-check gui --repo-root /path/to/project   # 127.0.0.1 でローカル起動しブラウザを開く
ccrule-check gui --no-open --port 9000          # URLだけ表示（ヘッドレス向け）
```
`GET /` がダッシュボード、`GET /api/audit?command=...` が結果 JSON。外部公開はしない。

## 検査ルールの足し方（`.claude/ccrule_check.json`）

### 「このファイルを編集するならこれを先に読め」を足す
```json
{ "required_reads": { "rules": [
  { "id": "read-api-before-handler",
    "when_edit_glob": "src/handlers/**",
    "must_read": ["docs/design/*-api.yaml"],
    "match": "all",
    "why": "ハンドラ実装前に API 契約を読むこと" }
] } }
```

### hook の挙動テストを足す
```json
{ "hook_tests": { "tests": [
  { "id": "my-guard-blocks-x", "hook": ".claude/hooks/my_guard.py",
    "input": { "hook_event_name": "PreToolUse", "tool_name": "Write",
               "tool_input": { "file_path": "secret.env" } },
    "expect": "block" }
] } }
```

`$comment` / `$...` 始まりのキーは無視されるので、設定中にメモを書いてよい。

## CI での使い方
```bash
ccrule-check static    # 静的監査は CI 向き（transcript 非依存）
ccrule-check hooks     # hook の動作も CI で固定できる
```
reads はローカルのセッション記録に依存するため、CI ではなく作業端末で回す想定。
