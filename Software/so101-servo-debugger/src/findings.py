"""Common result type: every check returns findings, each with a fix."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from enum import IntEnum


class Severity(IntEnum):
    OK = 0
    INFO = 1
    WARNING = 2
    ERROR = 3
    CRITICAL = 4


@dataclass
class Finding:
    severity: Severity
    title: str
    detail: str = ""
    fix: list[str] = field(default_factory=list)

    def render(self) -> str:
        lines = [f"[{self.severity.name:8}] {self.title}"]
        if self.detail:
            lines += [f"           {line}" for line in self.detail.splitlines()]
        for step in self.fix:
            lines.append(f"           fix: {step}")
        return "\n".join(lines)


def print_findings(findings: list[Finding]) -> None:
    for finding in findings:
        print(finding.render())


def worst(findings: list[Finding]) -> Severity:
    return max((f.severity for f in findings), default=Severity.OK)


def print_power_warning() -> None:
    """White on red in a terminal, plain text in a pipe or log."""
    red, off = ("\033[1;97;41m", "\033[0m") if sys.stdout.isatty() else ("", "")
    for line in ("", "  DANGER: DO NOT PLUG IN A 12 V ADAPTER", "  Both arms use 5 V ONLY. 12 V can burn the servos.", ""):
        print(f"{red}{line:<54}{off}")
