"""検査結果の表現と整形出力。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import List

PASS = "pass"
FAIL = "fail"
WARN = "warn"
SKIP = "skip"

_SYMBOL = {PASS: "✓", FAIL: "✗", WARN: "!", SKIP: "-"}
_COLOR = {PASS: "\033[32m", FAIL: "\033[31m", WARN: "\033[33m", SKIP: "\033[90m"}
_RESET = "\033[0m"


@dataclass
class Finding:
    check: str          # "static" / "reads" / "hooks"
    rule_id: str
    status: str         # PASS / FAIL / WARN / SKIP
    message: str
    detail: str = ""    # 任意の補足(複数行可)


@dataclass
class Report:
    findings: List[Finding] = field(default_factory=list)

    def add(self, f: Finding) -> None:
        self.findings.append(f)

    def counts(self) -> dict:
        c = {PASS: 0, FAIL: 0, WARN: 0, SKIP: 0}
        for f in self.findings:
            c[f.status] = c.get(f.status, 0) + 1
        return c

    @property
    def failed(self) -> bool:
        return any(f.status == FAIL for f in self.findings)

    def to_text(self, color: bool = True) -> str:
        lines = []
        current = None
        for f in self.findings:
            if f.check != current:
                current = f.check
                lines.append(f"\n[{f.check}]")
            sym = _SYMBOL.get(f.status, "?")
            if color:
                sym = f"{_COLOR.get(f.status, '')}{sym}{_RESET}"
            lines.append(f"  {sym} {f.rule_id}: {f.message}")
            if f.detail:
                for dl in f.detail.splitlines():
                    lines.append(f"      {dl}")
        c = self.counts()
        lines.append(
            f"\n結果: {c[PASS]} pass / {c[FAIL]} fail / {c[WARN]} warn / {c[SKIP]} skip"
        )
        return "\n".join(lines).lstrip("\n")

    def to_json(self) -> str:
        return json.dumps(
            {"findings": [asdict(f) for f in self.findings], "counts": self.counts()},
            ensure_ascii=False,
            indent=2,
        )
