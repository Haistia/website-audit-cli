"""Result types shared by every check."""
from __future__ import annotations

from dataclasses import asdict, dataclass

PASS, WARN, FAIL, INFO = "pass", "warn", "fail", "info"
ORDER = {FAIL: 0, WARN: 1, INFO: 2, PASS: 3}


@dataclass
class Finding:
    check: str
    status: str
    title: str
    detail: str = ""
    url: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def summarize(findings: list[Finding]) -> dict[str, int]:
    out = {PASS: 0, WARN: 0, FAIL: 0, INFO: 0}
    for f in findings:
        out[f.status] += 1
    return out
