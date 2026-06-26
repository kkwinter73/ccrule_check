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

オプション: `--repo-root PATH` / `--transcript PATH` / `--json` / `--no-color`。
gui: `--port N`（既定 8765）/ `--no-open`。 init: `--force`（既存を上書き）。
終了コード: fail が1件でもあれば 1（CI で使える）。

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
