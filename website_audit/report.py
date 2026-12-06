"""Text, JSON and Markdown renderings of a run."""
from __future__ import annotations

import json

from .model import ORDER, Finding, summarize

LABEL = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "info": "INFO"}


def _sorted(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: ORDER[f.status])


def as_text(target: str, findings: list[Finding], requests: int) -> str:
    lines = [f"website-audit report for {target}", ""]
    current = None
    for f in findings:
        if f.check != current:
            current = f.check
            lines.append(f"[{current}]")
        lines.append(f"  {LABEL[f.status]}  {f.title}")
        if f.detail:
            lines.append(f"        {f.detail}")
    s = summarize(findings)
    lines += ["", f"{s['fail']} fail, {s['warn']} warn, {s['pass']} pass, {s['info']} info ({requests} requests)"]
    return "\n".join(lines)


def as_json(target: str, findings: list[Finding], requests: int) -> str:
    return json.dumps({"target": target, "summary": summarize(findings), "requests": requests,
                       "findings": [f.to_dict() for f in findings]}, indent=2, ensure_ascii=False)


def as_markdown(target: str, findings: list[Finding], requests: int) -> str:
    s = summarize(findings)
    lines = [f"# website-audit report: {target}", "",
             f"{s['fail']} fail, {s['warn']} warn, {s['pass']} pass, {s['info']} info ({requests} requests)", "",
             "| Status | Check | Finding | Detail |", "|---|---|---|---|"]
    for f in _sorted(findings):
        detail = f.detail.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {LABEL[f.status]} | {f.check} | {f.title} | {detail} |")
    return "\n".join(lines) + "\n"
