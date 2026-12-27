"""Core checks for handoff-ready. Standard library only."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

# A resumable handoff answers three questions, in English or Chinese:
# what is done, what is next, and what will bite the next person.
REQUIRED_SECTIONS: dict[str, tuple[str, ...]] = {
    "done": ("done", "completed", "已完成", "完成情况", "完了", "やったこと"),
    "next": ("next", "next steps", "下一步", "后续", "次のステップ", "次にやること"),
    "pitfalls": (
        "pitfalls",
        "risks",
        "gotchas",
        "坑",
        "风险",
        "注意事项",
        "注意点",
        "落とし穴",
    ),
}

PLACEHOLDERS = {"todo", "tbd", "待填", "待补充", "xxx", "...", "…"}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "JWT",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    ),
    ("bearer token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{20,}")),
    (
        "password assignment",
        re.compile(r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*\S+"),
    ),
    (
        "API key assignment",
        re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|secret)\s*[:=]\s*[\"']?[A-Za-z0-9._~+/=-]{16,}"),
    ),
)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


@dataclass
class Issue:
    level: str  # "error" or "warning"
    code: str
    message: str
    line: int | None = None

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "line": self.line,
        }


@dataclass
class Clue:
    """A freshness clue the checker picked up, shown verbatim so a human
    can judge whether it is real evidence or boilerplate."""

    kind: str  # "date", "done-evidence", or "next-condition"
    text: str
    line: int | None = None

    def to_dict(self) -> dict:
        return {"kind": self.kind, "text": self.text, "line": self.line}


@dataclass
class Report:
    path: str
    issues: list[Issue] = field(default_factory=list)
    clues: list[Clue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "ok": self.ok,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
            "clues": [c.to_dict() for c in self.clues],
        }


def _normalise_heading(text: str) -> str:
    text = re.sub(r"[*_`]", "", text).strip().lower()
    text = re.sub(r"^\d+[.)、\s]*", "", text)
    return text.strip(" :：")


def _section_key(heading: str) -> str | None:
    normalised = _normalise_heading(heading)
    for key, aliases in REQUIRED_SECTIONS.items():
        for alias in aliases:
            if normalised == alias or normalised.startswith(alias + " ") or normalised.startswith(alias + "：") or normalised.startswith(alias + ":"):
                return key
    return None


FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _fenced_lines(lines: list[str]) -> set[int]:
    """Line numbers inside fenced code blocks (``` or ~~~), fences included."""
    fenced: set[int] = set()
    in_fence = False
    for index, line in enumerate(lines, start=1):
        if FENCE_RE.match(line):
            fenced.add(index)
            in_fence = not in_fence
        elif in_fence:
            fenced.add(index)
    return fenced


def _parse_sections(
    lines: list[str], fenced: set[int]
) -> dict[str, tuple[int, list[str]]]:
    """Return {section_key: (heading_line_number, body_lines)}."""
    sections: dict[str, tuple[int, list[str]]] = {}
    current_key: str | None = None
    current_level = 0
    for index, line in enumerate(lines, start=1):
        if index in fenced:
            # Example headings inside code blocks are not real sections,
            # and code does not count as section content.
            continue
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            key = _section_key(match.group(2))
            if key is not None and key not in sections:
                sections[key] = (index, [])
                current_key, current_level = key, level
                continue
            if current_key is not None and level <= current_level:
                current_key = None
            continue
        if current_key is not None:
            sections[current_key][1].append(line)
    return sections


def _meaningful_body(body: list[str]) -> list[str]:
    meaningful = []
    for line in body:
        text = LIST_PREFIX_RE.sub("", line).strip()
        if text:
            meaningful.append(text)
    return meaningful


def _is_placeholder(item: str) -> bool:
    text = item.strip(" .。").lower()
    if text in PLACEHOLDERS:
        return True
    # Unfilled template text such as "<what is finished, and where>".
    return text.startswith("<") and text.endswith(">")


DATE_RE = re.compile(r"\b20\d{2}[-/]\d{1,2}[-/]\d{1,2}\b")
EVIDENCE_RE = re.compile(
    r"(?i)verified|tested|tests? pass|confirmed|checked|evidence|"
    r"确认|验证|核对|实测|测试通过|確認|検証|テスト"
)
CONDITION_RE = re.compile(
    r"(?i)\bif\b|\bwhen\b|\bonce\b|\bafter\b|\bbefore\b|\buntil\b|"
    r"如果|若|之后|之前|条件|場合|たら|まで|確認したら"
)


def _freshness_warnings(lines, fenced, sections):
    """Form can be complete while content is stale. Warn, never fail:
    no date anywhere, Done without evidence, Next without conditions."""
    issues = []
    clues = []
    for i, line in enumerate(lines, 1):
        if i not in fenced and DATE_RE.search(line):
            clues.append(Clue("date", line.strip(), i))
            break
    visible = "\n".join(
        line for i, line in enumerate(lines, 1) if i not in fenced
    )
    if not DATE_RE.search(visible):
        issues.append(Issue(
            "warning", "no-date",
            "no date found; add a last-verified date so the next reader can judge freshness",
        ))
    for key, pattern, code, message, kind in (
        ("done", EVIDENCE_RE, "done-no-evidence",
         "section 'done' states completion without evidence; say how it was verified",
         "done-evidence"),
        ("next", CONDITION_RE, "next-no-condition",
         "section 'next' has no start/stop condition; say when to begin and when to stop",
         "next-condition"),
    ):
        if key in sections:
            heading_line, body = sections[key]
            meaningful = _meaningful_body(body)
            if meaningful and not all(_is_placeholder(i) for i in meaningful):
                hit = next((i for i in meaningful if pattern.search(i)), None)
                if hit is None:
                    issues.append(Issue("warning", code, message, heading_line))
                else:
                    clues.append(Clue(kind, hit, heading_line))
    return issues, clues


def check_text(text: str, path: Path, max_lines: int = 200, freshness: bool = True) -> Report:
    report = Report(path=str(path))
    lines = text.splitlines()
    fenced = _fenced_lines(lines)
    sections = _parse_sections(lines, fenced)

    for key, aliases in REQUIRED_SECTIONS.items():
        if key not in sections:
            report.issues.append(
                Issue(
                    "error",
                    "missing-section",
                    f"missing required section '{key}' (accepted headings: {', '.join(aliases)})",
                )
            )
            continue
        heading_line, body = sections[key]
        meaningful = _meaningful_body(body)
        if not meaningful:
            report.issues.append(
                Issue("error", "empty-section", f"section '{key}' is empty", heading_line)
            )
        elif all(_is_placeholder(item) for item in meaningful):
            report.issues.append(
                Issue(
                    "error",
                    "placeholder-section",
                    f"section '{key}' contains only placeholder text",
                    heading_line,
                )
            )

    for index, line in enumerate(lines, start=1):
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                # Never echo the matched secret back into logs or CI output.
                report.issues.append(
                    Issue(
                        "error",
                        "possible-secret",
                        f"possible {label} on this line; remove it before sharing the handoff",
                        index,
                    )
                )

    for index, line in enumerate(lines, start=1):
        if index in fenced:
            continue
        for target in LINK_RE.findall(line):
            parsed = urlparse(target)
            if parsed.scheme or target.startswith("#") or target.startswith("mailto:"):
                continue
            local = unquote(parsed.path)
            if local and not (path.parent / local).exists():
                report.issues.append(
                    Issue(
                        "warning",
                        "broken-local-link",
                        f"local link target does not exist: {target}",
                        index,
                    )
                )

    if freshness:
        fresh_issues, report.clues = _freshness_warnings(lines, fenced, sections)
        report.issues.extend(fresh_issues)

    if max_lines > 0 and len(lines) > max_lines:
        report.issues.append(
            Issue(
                "warning",
                "too-long",
                f"handoff is {len(lines)} lines (limit {max_lines}); the next reader pays for every line, consider trimming to what is needed to resume",
            )
        )

    return report


def check_file(path: Path, max_lines: int = 200, freshness: bool = True) -> Report:
    return check_text(
        path.read_text(encoding="utf-8"), path,
        max_lines=max_lines, freshness=freshness,
    )


TEMPLATE = """# Handoff: <task name>

Last verified: <YYYY-MM-DD>

## Done
- <what is finished, and where the result lives>

## Next
- <the single next step, in execution order>

## Pitfalls
- <failed approaches, unreliable sources, known risks, unfinished parts>
"""
