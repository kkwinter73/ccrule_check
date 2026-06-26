"""`ccrule-check gui` — 白黒ミニマルのローカル Web ダッシュボード(stdlib のみ)。

http.server で起動し、ブラウザから検査を実行・再実行できる。
  GET /                  → ダッシュボード(HTML)
  GET /api/audit?command=audit|static|reads|hooks → 検査結果 JSON
"""
from __future__ import annotations

import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from .engine import run_checks, COMMANDS

# /check-adr が結果を書き出す先（GUI で閲覧するための受け渡しファイル）。
REVIEW_RELPATH = os.path.join(".claude", "ccrule-review.json")


def _load_review(repo_root: str) -> dict:
    """/check-adr が保存したレビュー JSON を Finding 形式に正規化して返す。"""
    path = os.path.join(repo_root, REVIEW_RELPATH)
    base = {"repo_root": os.path.abspath(repo_root), "command": "check-adr"}
    if not os.path.isfile(path):
        base["findings"] = [{
            "check": "check-adr", "rule_id": "review", "status": "skip",
            "message": "まだレビューがありません。セッションで /check-adr を実行してください。",
            "detail": "",
        }]
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        findings = []
        for x in data.get("findings", []):
            findings.append({
                "check": "check-adr",
                "rule_id": x.get("file") or x.get("rule_id", "?"),
                "status": x.get("status", "skip"),
                "message": x.get("message", ""),
                "detail": x.get("detail", ""),
            })
        base["findings"] = findings
        base["generated_at"] = data.get("generated_at", "")
        base["target"] = data.get("command", data.get("target", ""))
    counts = {"pass": 0, "fail": 0, "warn": 0, "skip": 0}
    for f in base["findings"]:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    base["counts"] = counts
    return base

PAGE = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ccrule_check</title>
<style>
  :root{ --ink:#111; --paper:#fff; --hair:#e6e6e6; --mute:#9a9a9a; }
  *{ box-sizing:border-box; }
  body{ margin:0; background:var(--paper); color:var(--ink);
        font:13px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  .wrap{ max-width:760px; margin:0 auto; padding:48px 28px 80px; }
  header{ display:flex; align-items:baseline; justify-content:space-between;
          border-bottom:1px solid var(--ink); padding-bottom:14px; }
  h1{ font-size:15px; font-weight:600; letter-spacing:.5px; margin:0; }
  .repo{ color:var(--mute); font-size:11px; margin-top:6px; word-break:break-all; }
  nav{ display:flex; gap:6px; margin:22px 0 8px; }
  nav button{ font:inherit; background:var(--paper); color:var(--ink);
        border:1px solid var(--hair); padding:5px 12px; cursor:pointer;
        letter-spacing:.5px; text-transform:uppercase; font-size:11px; }
  nav button:hover{ border-color:var(--ink); }
  nav button[aria-pressed="true"]{ background:var(--ink); color:var(--paper); border-color:var(--ink); }
  .spacer{ flex:1; }
  .icon{ font:inherit; background:none; border:1px solid var(--hair); cursor:pointer;
         padding:5px 10px; }
  .icon:hover{ border-color:var(--ink); }
  .summary{ display:flex; gap:18px; margin:18px 0 6px; font-size:12px; letter-spacing:.5px; }
  .summary b{ font-weight:600; } .summary .x{ color:var(--mute); }
  .bar{ height:6px; background:var(--hair); margin:4px 0 26px; }
  .bar > i{ display:block; height:100%; background:var(--ink); }
  .group{ margin:26px 0 0; }
  .group h2{ font-size:10px; letter-spacing:2px; text-transform:uppercase;
             color:var(--mute); margin:0 0 8px; font-weight:600; }
  .row{ display:flex; align-items:flex-start; gap:10px; padding:7px 0;
        border-top:1px solid var(--hair); }
  .row.fail{ border-left:2px solid var(--ink); padding-left:12px; margin-left:-14px; }
  .mk{ width:14px; text-align:center; flex:none; }
  .row.fail .mk, .row.fail .msg{ font-weight:600; }
  .skip .mk,.skip .msg{ color:var(--mute); }
  .warn .mk{ font-weight:600; }
  .id{ color:var(--mute); }
  .body{ flex:1; }
  .det{ white-space:pre-wrap; color:var(--mute); font-size:12px; margin:4px 0 2px;
        border-left:1px solid var(--hair); padding-left:10px; display:none; }
  .row.open .det{ display:block; }
  .row.has .body{ cursor:pointer; }
  .car{ color:var(--mute); flex:none; visibility:hidden; }
  .row.has .car{ visibility:visible; }
  footer{ margin-top:46px; color:var(--mute); font-size:11px;
          border-top:1px solid var(--hair); padding-top:12px; }
  .empty{ color:var(--mute); padding:40px 0; text-align:center; }
</style></head>
<body><div class="wrap">
  <header>
    <div><h1>ccrule_check</h1><div class="repo" id="repo">—</div></div>
    <div id="when" style="color:var(--mute);font-size:11px"></div>
  </header>
  <nav id="nav">
    <button data-cmd="audit" aria-pressed="true">audit</button>
    <button data-cmd="static">static</button>
    <button data-cmd="reads">reads</button>
    <button data-cmd="hooks">hooks</button>
    <button data-cmd="check-adr">check-adr</button>
    <span class="spacer"></span>
    <button class="icon" id="run" title="再実行">&#x27F3;</button>
  </nav>
  <div id="out"><div class="empty">…</div></div>
  <footer>black on white · stdlib only · ccrule_check</footer>
</div>
<script>
let CMD = new URLSearchParams(location.search).get("cmd") || "audit";
const SYM = {pass:"✓", fail:"✗", warn:"!", skip:"–"};
const $ = s => document.querySelector(s);

function esc(s){ return (s||"").replace(/[&<>]/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c])); }

function render(d){
  $("#repo").textContent = d.repo_root;
  $("#when").textContent = d.command;
  const c = d.counts, total = c.pass+c.fail+c.warn+c.skip;
  const ratio = total ? Math.round(c.pass/total*100) : 0;
  const groups = {};
  d.findings.forEach(f => (groups[f.check] = groups[f.check]||[]).push(f));
  let html = `<div class="summary">
      <span><b>${c.pass}</b> pass</span>
      <span class="${c.fail?'':'x'}"><b>${c.fail}</b> fail</span>
      <span class="${c.warn?'':'x'}"><b>${c.warn}</b> warn</span>
      <span class="x"><b>${c.skip}</b> skip</span></div>
    <div class="bar"><i style="width:${ratio}%"></i></div>`;
  if(!d.findings.length) html += `<div class="empty">該当なし</div>`;
  for(const g in groups){
    html += `<div class="group"><h2>${esc(g)}</h2>`;
    for(const f of groups[g]){
      const has = f.detail ? "has" : "";
      html += `<div class="row ${f.status} ${has}">
        <span class="mk">${SYM[f.status]||"?"}</span>
        <div class="body">
          <span class="msg">${esc(f.rule_id)}</span>
          <span class="id"> — ${esc(f.message)}</span>
          ${f.detail?`<div class="det">${esc(f.detail)}</div>`:""}
        </div><span class="car">&#x203A;</span></div>`;
    }
    html += `</div>`;
  }
  $("#out").innerHTML = html;
  document.querySelectorAll(".row.has .body").forEach(b=>{
    b.onclick = () => b.closest(".row").classList.toggle("open");
  });
}

async function load(){
  $("#out").innerHTML = `<div class="empty">running…</div>`;
  try{
    const r = await fetch(`/api/audit?command=${CMD}`);
    render(await r.json());
  }catch(e){ $("#out").innerHTML = `<div class="empty">error: ${esc(""+e)}</div>`; }
}

$("#nav").addEventListener("click", e=>{
  const b = e.target.closest("button[data-cmd]"); if(!b) return;
  CMD = b.dataset.cmd;
  document.querySelectorAll("[data-cmd]").forEach(x=>x.setAttribute("aria-pressed", x===b));
  load();
});
$("#run").onclick = load;
document.querySelectorAll("[data-cmd]").forEach(x=>x.setAttribute("aria-pressed", x.dataset.cmd===CMD));
load();
</script></body></html>
"""


def _make_handler(repo_root: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # 静かに
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
                return
            if parsed.path == "/api/audit":
                qs = parse_qs(parsed.query)
                command = (qs.get("command") or ["audit"])[0]
                try:
                    if command == "check-adr":
                        payload = _load_review(repo_root)
                    else:
                        if command not in COMMANDS:
                            command = "audit"
                        report = run_checks(command, repo_root)
                        payload = {
                            "repo_root": os.path.abspath(repo_root),
                            "command": command,
                            "findings": [f.__dict__ for f in report.findings],
                            "counts": report.counts(),
                        }
                    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    self._send(200, body, "application/json; charset=utf-8")
                except Exception as e:  # noqa: BLE001
                    body = json.dumps({"error": str(e)}).encode("utf-8")
                    self._send(500, body, "application/json; charset=utf-8")
                return
            self._send(404, b"not found", "text/plain")

    return Handler


def serve_gui(repo_root: str, port: int = 8765, open_browser: bool = True) -> int:
    repo_root = os.path.abspath(repo_root)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), _make_handler(repo_root))
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"ccrule_check GUI: {url}")
    print(f"対象リポ: {repo_root}")
    print("停止: Ctrl-C")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n停止しました。")
    finally:
        httpd.server_close()
    return 0
