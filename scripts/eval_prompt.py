#!/usr/bin/env python3
"""
eval_prompt.py -- Deterministic offline prompt & agent output evaluator.

Part of Prompt Eval Guard (YouraLabs).
Python 3.9+ standard library only. Zero network calls. Explicit UTF-8 I/O.
ASCII-safe terminal output across Windows, macOS, and Linux.
"""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import html
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

SEVERITY_ORDER = {
    "CRITICAL": 4,
    "HIGH": 3,
    "MEDIUM": 2,
    "LOW": 1,
    "INFO": 0,
}

BUZZWORDS = (
    "world-class",
    "best-in-class",
    "cutting-edge",
    "synergy",
    "game-changing",
    "revolutionary",
    "next-generation",
    "seamless",
    "seamlessly",
    "leverage",
    "delve",
    "unlock",
    "supercharge",
    "state-of-the-art",
    "holistic",
    "paradigm shift",
    "transformative",
    "groundbreaking",
    "elevate",
    "turnkey",
    "skyrocket",
    "best ideas",
    "truly awesome",
    "next-level",
)

BUZZWORD_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(term) for term in sorted(BUZZWORDS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

OBJECTIVE_PATTERN = re.compile(
    r"\b(objective|goal|task|purpose|mission|your\s+job\s+is\s+to|deliverable|expected\s+outcome|"
    r"audit\s+the\s+provided|evaluate\s+the\s+provided|summarize\s+the\s+provided|review\s+the\s+provided)\b",
    re.IGNORECASE,
)

FORMAT_PATTERN = re.compile(
    r"\b(output\s+format|output\s+schema|response\s+format|return\s+json|json\s+schema|"
    r"json\s+object|markdown\s+table|exact\s+schema|yaml|csv|numbered\s+list|"
    r"bullet\s+list|required\s+sections?|columns?:|table\s+with\s+columns|schema:)\b",
    re.IGNORECASE,
)

CONSTRAINT_PATTERN = re.compile(
    r"\b(constraints?|boundaries|must\s+not|do\s+not|don't|never|cannot|"
    r"only\s+flag|only\s+use|only\s+include|only\s+reference|strictly|"
    r"limit(?:ed|s)?\s+to|at\s+most|no\s+more\s+than|maximum\s+(?:of\s+)?\d+|"
    r"maximum\s+(?:length|words?|tokens?|lines?|chars?|characters?|items?|bullets?)|"
    r"max\s+\d+|must\s+not\s+exceed|do\s+not\s+exceed|out\s+of\s+scope|prohibited|forbidden)\b",
    re.IGNORECASE,
)

GROUNDING_PATTERN = re.compile(
    r"\b(grounding|evidence|cite|citations?|source\s+text|sources?|provided\s+input|"
    r"attached\s+context|verified\s+facts?|assumptions?|do\s+not\s+invent|"
    r"never\s+invent|no\s+fabrication|ungrounded|quote(?:d)?\s+line|section\s+heading)\b",
    re.IGNORECASE,
)

FALLBACK_PATTERN = re.compile(
    r"\b(edge\s+cases?|fallback|if\s+(?:the\s+)?(?:input|draft|data|context|field|value)\s+is\s+"
    r"(?:empty|missing|absent|blank|invalid|ambiguous|unclear|incomplete)|"
    r"missing\s+(?:input|fields?|context|data)|ambiguous|unclear|unknown|"
    r"clarifying\s+question|needs_input|unverified|instead\s+of\s+guessing|cannot\s+determine)\b",
    re.IGNORECASE,
)

VERIFICATION_PATTERN = re.compile(
    r"\b(verification|verify|checklist|acceptance\s+criteria|eval\s+criteria|"
    r"evaluation\s+criteria|self-check|pass/fail|rubric|before\s+responding|"
    r"before\s+finalizing|validate|validation|quality\s+gate|double-check)\b",
    re.IGNORECASE,
)

ROLE_AUDIENCE_PATTERN = re.compile(
    r"\b(role|audience|you\s+are\s+a|you\s+are\s+an|act\s+as|persona|"
    r"target\s+reader|written\s+for|intended\s+for|reviewers?|engineers?|"
    r"managers?|analysts?|operators?|stakeholders?|developers?)\b",
    re.IGNORECASE,
)

PREFERRED_JSON_KEYS = (
    "prompt",
    "system",
    "system_prompt",
    "instruction",
    "instructions",
    "content",
    "output",
    "response",
    "text",
    "messages",
)

RULE_METADATA: Dict[str, Tuple[str, str, int]] = {
    "PEG-001": ("CRITICAL", "Missing objective or goal statement", 20),
    "PEG-002": ("HIGH", "Missing explicit output schema or format", 15),
    "PEG-003": ("HIGH", "Missing constraints or scope boundaries", 15),
    "PEG-004": ("MEDIUM", "Vague buzzword fluff density", 8),
    "PEG-005": ("HIGH", "Missing grounding or evidence rule", 12),
    "PEG-006": ("MEDIUM", "Missing edge-case or fallback instruction", 8),
    "PEG-007": ("HIGH", "Oversized prompt exceeding token budget", 10),
    "PEG-008": ("LOW", "Duplicate instruction lines", 4),
    "PEG-009": ("MEDIUM", "Missing verification or eval criteria", 6),
    "PEG-010": ("INFO", "Missing role or audience context", 2),
}


@dataclass
class Finding:
    rule_id: str
    severity: str
    title: str
    penalty: int
    evidence: str
    fix: str


@dataclass
class EvalMetrics:
    chars: int
    words: int
    lines: int
    estimated_tokens: int
    max_tokens: int
    buzzword_count: int
    buzzword_density_pct: float
    duplicate_line_count: int


@dataclass
class EvalReport:
    source: str
    score: int
    grade: str
    metrics: EvalMetrics
    findings: List[Finding]
    passed_rules: List[str]


def estimate_tokens(text: str) -> int:
    """Estimate token count using the chars/4 heuristic."""
    if not text:
        return 0
    return max(1, round(len(text) / 4))


def compute_grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _flatten_json_text(value: Any, parts: List[str]) -> None:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            parts.append(stripped)
    elif isinstance(value, list):
        for item in value:
            _flatten_json_text(item, parts)
    elif isinstance(value, dict):
        matched = False
        for key in PREFERRED_JSON_KEYS:
            if key in value:
                matched = True
                _flatten_json_text(value[key], parts)
        if not matched:
            for item in value.values():
                _flatten_json_text(item, parts)


def extract_text_from_file(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        parts: List[str] = []
        _flatten_json_text(data, parts)
        return "\n".join(parts)
    return raw


def find_duplicate_lines(text: str) -> List[Tuple[str, int]]:
    normalized_counts: Counter = Counter()
    display_map: Dict[str, str] = {}
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line.strip())
        if len(cleaned) < 20:
            continue
        # Ignore bare markdown separators or horizontal rules
        if re.fullmatch(r"[-=*_`#|: ]+", cleaned):
            continue
        key = cleaned.lower()
        normalized_counts[key] += 1
        display_map.setdefault(key, cleaned)
    duplicates = [
        (display_map[key], count)
        for key, count in normalized_counts.items()
        if count > 1
    ]
    duplicates.sort(key=lambda item: (-item[1], item[0]))
    return duplicates


def evaluate_text(
    text: str,
    source: str = "<input>",
    max_tokens: int = 4000,
) -> EvalReport:
    if max_tokens < 1:
        raise ValueError("max_tokens must be >= 1")

    chars = len(text)
    words_list = re.findall(r"\S+", text)
    word_count = len(words_list)
    line_count = len(text.splitlines()) if text else 0
    est_tokens = estimate_tokens(text)

    buzz_matches = [m.group(0).lower() for m in BUZZWORD_PATTERN.finditer(text)]
    buzz_count = len(buzz_matches)
    buzz_density_pct = round((buzz_count / word_count) * 100.0, 2) if word_count else 0.0

    duplicates = find_duplicate_lines(text)
    dup_extra_count = sum(count - 1 for _, count in duplicates)

    findings: List[Finding] = []
    passed_rules: List[str] = []

    def add_finding(rule_id: str, evidence: str, fix: str) -> None:
        severity, title, penalty = RULE_METADATA[rule_id]
        findings.append(
            Finding(
                rule_id=rule_id,
                severity=severity,
                title=title,
                penalty=penalty,
                evidence=evidence,
                fix=fix,
            )
        )

    # PEG-001: Missing objective / goal
    if OBJECTIVE_PATTERN.search(text):
        passed_rules.append("PEG-001")
    else:
        add_finding(
            "PEG-001",
            "No explicit objective, goal, task, or deliverable statement detected.",
            "Add an '## Objective' line stating the exact task and measurable outcome.",
        )

    # PEG-002: Missing explicit output schema / format
    if FORMAT_PATTERN.search(text):
        passed_rules.append("PEG-002")
    else:
        add_finding(
            "PEG-002",
            "No explicit output schema, JSON keys, table columns, or section template found.",
            "Add an '## Output Format' section specifying exact headings, columns, or JSON keys.",
        )

    # PEG-003: Missing constraints / boundaries
    if CONSTRAINT_PATTERN.search(text):
        passed_rules.append("PEG-003")
    else:
        add_finding(
            "PEG-003",
            "No explicit constraints, length caps, or prohibited actions detected.",
            "Add a '## Constraints' list covering length limits, scope boundaries, and forbidden actions.",
        )

    # PEG-004: Vague buzzword fluff density (>= 3 hits or >= 2.0% with >= 2 hits)
    if buzz_count >= 3 or (buzz_count >= 2 and buzz_density_pct >= 2.0):
        top_terms = ", ".join(f"{term} ({cnt})" for term, cnt in Counter(buzz_matches).most_common(5))
        add_finding(
            "PEG-004",
            f"Detected {buzz_count} buzzword hit(s) ({buzz_density_pct:.2f}% of words): {top_terms}.",
            "Replace vague buzzwords with concrete metrics, deliverables, or testable standards.",
        )
    else:
        passed_rules.append("PEG-004")

    # PEG-005: Missing grounding / evidence rule
    if GROUNDING_PATTERN.search(text):
        passed_rules.append("PEG-005")
    else:
        add_finding(
            "PEG-005",
            "No rule instructing claims to be anchored to provided input or evidence.",
            "Add a grounding rule: 'Base every claim on provided input; do not invent facts or metrics.'",
        )

    # PEG-006: Missing edge-case / fallback instruction
    if FALLBACK_PATTERN.search(text):
        passed_rules.append("PEG-006")
    else:
        add_finding(
            "PEG-006",
            "No fallback behavior found for empty, missing, or ambiguous input.",
            "Add an '## Edge Cases & Fallback' rule defining what to return when input is missing or unclear.",
        )

    # PEG-007: Oversized prompt exceeding token budget
    if est_tokens > max_tokens:
        add_finding(
            "PEG-007",
            f"Estimated tokens ({est_tokens}) exceed budget ({max_tokens}) using chars/4 heuristic.",
            "Move long examples or static tables into reference files and remove redundant instructions.",
        )
    else:
        passed_rules.append("PEG-007")

    # PEG-008: Duplicate instruction lines
    if duplicates:
        sample_line, sample_count = duplicates[0]
        preview = sample_line if len(sample_line) <= 72 else sample_line[:69] + "..."
        add_finding(
            "PEG-008",
            f"{dup_extra_count} duplicate line(s) found; e.g. '{preview}' (x{sample_count}).",
            "Deduplicate repeated lines and retain a single canonical instruction.",
        )
    else:
        passed_rules.append("PEG-008")

    # PEG-009: Missing verification / eval criteria
    if VERIFICATION_PATTERN.search(text):
        passed_rules.append("PEG-009")
    else:
        add_finding(
            "PEG-009",
            "No verification checklist, rubric, or pass/fail acceptance criteria detected.",
            "Add a '## Verification Checklist' specifying 2-3 checks to run before returning output.",
        )

    # PEG-010: Missing role / audience context
    if ROLE_AUDIENCE_PATTERN.search(text):
        passed_rules.append("PEG-010")
    else:
        add_finding(
            "PEG-010",
            "No explicit role/persona or target audience context detected.",
            "Add a one-line '## Role & Audience' header naming who writes the response and for whom.",
        )

    findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.rule_id))
    total_penalty = sum(f.penalty for f in findings)
    score = max(0, 100 - total_penalty)
    grade = compute_grade(score)

    metrics = EvalMetrics(
        chars=chars,
        words=word_count,
        lines=line_count,
        estimated_tokens=est_tokens,
        max_tokens=max_tokens,
        buzzword_count=buzz_count,
        buzzword_density_pct=buzz_density_pct,
        duplicate_line_count=dup_extra_count,
    )
    return EvalReport(
        source=source,
        score=score,
        grade=grade,
        metrics=metrics,
        findings=findings,
        passed_rules=sorted(passed_rules),
    )


def format_text(report: EvalReport) -> str:
    m = report.metrics
    lines = [
        "PROMPT EVAL GUARD (YouraLabs)",
        f"Source: {report.source}",
        f"Score: {report.score}/100 (Grade {report.grade})",
        f"Metrics: tokens~={m.estimated_tokens}/{m.max_tokens} (chars/4) | words={m.words} | lines={m.lines} | chars={m.chars}",
        f"Fluff: buzzwords={m.buzzword_count} ({m.buzzword_density_pct:.2f}%) | duplicates={m.duplicate_line_count}",
        f"Findings: {len(report.findings)} | Passed: {len(report.passed_rules)}/10",
    ]
    if report.findings:
        lines.append("")
        lines.append("Issues:")
        for f in report.findings:
            lines.append(f"  [{f.severity}] {f.rule_id} (-{f.penalty}) {f.title}")
            lines.append(f"    Evidence: {f.evidence}")
            lines.append(f"    Fix: {f.fix}")
    else:
        lines.append("")
        lines.append("All 10 checks passed. Zero findings.")
    return "\n".join(lines) + "\n"


def format_markdown(report: EvalReport) -> str:
    m = report.metrics
    lines = [
        "# Prompt Eval Guard Report",
        "",
        f"- **Source:** `{report.source}`",
        f"- **Eval Score:** `{report.score}/100` (Grade **{report.grade}**)",
        f"- **Findings:** `{len(report.findings)}` | **Passed Rules:** `{len(report.passed_rules)}/10`",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Estimated Tokens (`chars/4` heuristic) | `{m.estimated_tokens}` / `{m.max_tokens}` |",
        f"| Words | `{m.words}` |",
        f"| Lines | `{m.lines}` |",
        f"| Characters | `{m.chars}` |",
        f"| Buzzword Hits | `{m.buzzword_count}` (`{m.buzzword_density_pct:.2f}%`) |",
        f"| Duplicate Lines | `{m.duplicate_line_count}` |",
        "",
        "## Findings",
        "",
    ]
    if report.findings:
        lines.extend([
            "| Rule | Severity | Penalty | Check | Evidence | Recommended Fix |",
            "|------|----------|---------|-------|----------|-----------------|",
        ])
        for f in report.findings:
            ev = f.evidence.replace("|", "\\|")
            fx = f.fix.replace("|", "\\|")
            lines.append(f"| `{f.rule_id}` | `{f.severity}` | `-{f.penalty}` | {f.title} | {ev} | {fx} |")
    else:
        lines.append("No issues found. All 10 rules (`PEG-001` through `PEG-010`) passed.")
    lines.append("")
    lines.append("## Rule Status")
    lines.append("")
    lines.append(f"- **Passed (`{len(report.passed_rules)}`):** " + (", ".join(f"`{r}`" for r in report.passed_rules) if report.passed_rules else "None"))
    failed_ids = [f.rule_id for f in report.findings]
    lines.append(f"- **Flagged (`{len(failed_ids)}`):** " + (", ".join(f"`{r}`" for r in failed_ids) if failed_ids else "None"))
    lines.append("")
    lines.append("> Note: Token count uses the `chars/4` approximation, not a model-specific tokenizer.")
    return "\n".join(lines) + "\n"


def format_json(report: EvalReport) -> str:
    payload = {
        "tool": "prompt-eval-guard",
        "author": "YouraLabs",
        "source": report.source,
        "score": report.score,
        "grade": report.grade,
        "metrics": asdict(report.metrics),
        "finding_count": len(report.findings),
        "passed_count": len(report.passed_rules),
        "passed_rules": report.passed_rules,
        "findings": [asdict(f) for f in report.findings],
    }
    return json.dumps(payload, indent=2) + "\n"


def _badge_color(severity: str) -> str:
    return {
        "CRITICAL": "#b91c1c",
        "HIGH": "#c2410c",
        "MEDIUM": "#a16207",
        "LOW": "#1d4ed8",
        "INFO": "#475569",
    }.get(severity, "#334155")


def _badge_bg(severity: str) -> str:
    return {
        "CRITICAL": "#fef2f2",
        "HIGH": "#fff7ed",
        "MEDIUM": "#fefce8",
        "LOW": "#eff6ff",
        "INFO": "#f1f5f9",
    }.get(severity, "#f1f5f9")


def format_html(report: EvalReport) -> str:
    m = report.metrics
    score_color = "#15803d" if report.score >= 85 else ("#a16207" if report.score >= 65 else "#b91c1c")
    finding_map = {f.rule_id: f for f in report.findings}

    rule_rows = []
    for rule_id, (sev, title, penalty) in RULE_METADATA.items():
        if rule_id in finding_map:
            status_html = f'<span class="pill" style="color:{_badge_color(sev)};background:{_badge_bg(sev)};border-color:{_badge_color(sev)}33;">FAIL (-{penalty})</span>'
        else:
            status_html = '<span class="pill" style="color:#15803d;background:#f0fdf4;border-color:#15803d33;">PASS</span>'
        rule_rows.append(
            "<tr>"
            f"<td><code>{html.escape(rule_id)}</code></td>"
            f'<td><span class="pill" style="color:{_badge_color(sev)};background:{_badge_bg(sev)};border-color:{_badge_color(sev)}33;">{html.escape(sev)}</span></td>'
            f"<td>{html.escape(title)}</td>"
            f"<td>{status_html}</td>"
            "</tr>"
        )

    if report.findings:
        finding_cards = []
        for f in report.findings:
            c = _badge_color(f.severity)
            bg = _badge_bg(f.severity)
            finding_cards.append(
                f'<div class="finding" style="border-left:4px solid {c};">'
                '<div class="finding-head">'
                f'<span class="pill" style="color:{c};background:{bg};border-color:{c}33;">{html.escape(f.severity)}</span>'
                f'<strong><code>{html.escape(f.rule_id)}</code> {html.escape(f.title)}</strong>'
                f'<span class="penalty">-{f.penalty} pts</span>'
                "</div>"
                f'<p><strong>Evidence:</strong> {html.escape(f.evidence)}</p>'
                f'<p><strong>Recommended fix:</strong> {html.escape(f.fix)}</p>'
                "</div>"
            )
        findings_section = "\n".join(finding_cards)
    else:
        findings_section = '<div class="empty-ok">All 10 checks passed with zero findings.</div>'

    token_pct = min(100, round((m.estimated_tokens / max(1, m.max_tokens)) * 100))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prompt Eval Guard Report - {html.escape(report.source)}</title>
<style>
  :root {{
    color-scheme: light;
    --bg: #f8fafc;
    --card: #ffffff;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #475569;
    --accent: #0f766e;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }}
  .wrap {{ max-width: 980px; margin: 0 auto; padding: 32px 20px 48px; }}
  .header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 16px; margin-bottom: 24px;
  }}
  .brand {{ font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); }}
  h1 {{ margin: 4px 0 0; font-size: 26px; }}
  .source {{ color: var(--muted); font-size: 14px; margin-top: 4px; }}
  .score-box {{
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 24px; text-align: right; min-width: 170px;
  }}
  .score-num {{ font-size: 36px; font-weight: 800; color: {score_color}; line-height: 1; }}
  .score-sub {{ font-size: 13px; color: var(--muted); margin-top: 4px; }}
  .bar-bg {{ height: 8px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 8px; }}
  .bar-fill {{ height: 100%; width: {report.score}%; background: {score_color}; }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px; margin-bottom: 24px;
  }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px 18px;
  }}
  .metric-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  .metric-val {{ font-size: 22px; font-weight: 700; margin-top: 4px; }}
  .metric-note {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
  .section {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 20px; margin-bottom: 20px;
  }}
  h2 {{ margin: 0 0 14px; font-size: 18px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }}
  th {{ font-size: 12px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; }}
  tr:last-child td {{ border-bottom: none; }}
  .pill {{
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 11px; font-weight: 700; border: 1px solid transparent;
  }}
  .finding {{
    border: 1px solid var(--border); border-radius: 10px;
    padding: 14px 16px; margin-bottom: 12px; background: #ffffff;
  }}
  .finding:last-child {{ margin-bottom: 0; }}
  .finding-head {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 6px; }}
  .penalty {{ margin-left: auto; font-size: 12px; font-weight: 700; color: #b91c1c; }}
  .finding p {{ margin: 4px 0; font-size: 14px; color: #1e293b; }}
  .empty-ok {{
    background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534;
    padding: 16px; border-radius: 10px; font-weight: 600;
  }}
  .footer {{ font-size: 12px; color: var(--muted); text-align: center; margin-top: 24px; }}
  code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-size: 0.92em; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div>
        <div class="brand">YouraLabs &middot; Prompt Eval Guard</div>
        <h1>Prompt &amp; Output Audit Dashboard</h1>
        <div class="source">Source: <code>{html.escape(report.source)}</code></div>
      </div>
      <div class="score-box">
        <div class="score-num">{report.score}/100</div>
        <div class="score-sub">Grade {html.escape(report.grade)} &middot; {len(report.passed_rules)}/10 passed</div>
        <div class="bar-bg"><div class="bar-fill"></div></div>
      </div>
    </div>

    <div class="grid">
      <div class="card">
        <div class="metric-label">Estimated Tokens</div>
        <div class="metric-val">{m.estimated_tokens}</div>
        <div class="metric-note">{token_pct}% of {m.max_tokens} budget (chars/4)</div>
      </div>
      <div class="card">
        <div class="metric-label">Words / Lines</div>
        <div class="metric-val">{m.words} / {m.lines}</div>
        <div class="metric-note">{m.chars} characters</div>
      </div>
      <div class="card">
        <div class="metric-label">Buzzword Density</div>
        <div class="metric-val">{m.buzzword_density_pct:.2f}%</div>
        <div class="metric-note">{m.buzzword_count} fluff term hit(s)</div>
      </div>
      <div class="card">
        <div class="metric-label">Duplicate Lines</div>
        <div class="metric-val">{m.duplicate_line_count}</div>
        <div class="metric-note">Repeated 20+ char lines</div>
      </div>
    </div>

    <div class="section">
      <h2>Findings ({len(report.findings)})</h2>
      {findings_section}
    </div>

    <div class="section">
      <h2>Rule Matrix (PEG-001 to PEG-010)</h2>
      <table>
        <thead><tr><th>Rule</th><th>Severity</th><th>Check</th><th>Status</th></tr></thead>
        <tbody>
          {"".join(rule_rows)}
        </tbody>
      </table>
    </div>

    <div class="footer">
      Generated offline by Prompt Eval Guard (YouraLabs). Token estimate uses the chars/4 heuristic.
    </div>
  </div>
</body>
</html>
"""


def should_fail(findings: Sequence[Finding], fail_on: Optional[str]) -> bool:
    if not fail_on:
        return False
    threshold = SEVERITY_ORDER[fail_on.upper()]
    return any(SEVERITY_ORDER[f.severity] >= threshold for f in findings)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate prompts, system prompts, or agent outputs across PEG-001 to PEG-010."
    )
    parser.add_argument("path", help="Input file (.md, .txt, or .json)")
    parser.add_argument(
        "--format",
        choices=("text", "md", "json", "html"),
        default="text",
        help="Output report format (default: text)",
    )
    parser.add_argument("--out", help="Write UTF-8 report to this file instead of stdout")
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=4000,
        help="Token budget threshold for PEG-007 (default: 4000)",
    )
    parser.add_argument(
        "--fail-on",
        choices=("critical", "high", "medium", "low", "info"),
        help="Exit 1 when any finding meets or exceeds this severity",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    target = Path(args.path)
    if not target.is_file():
        print(f"ERROR: Input file not found: {target}", file=sys.stderr)
        return 2

    if target.suffix.lower() not in {".md", ".txt", ".json"}:
        print(
            f"ERROR: Unsupported file extension '{target.suffix}'. Use .md, .txt, or .json.",
            file=sys.stderr,
        )
        return 2

    if args.max_tokens < 1:
        print("ERROR: --max-tokens must be >= 1.", file=sys.stderr)
        return 2

    try:
        text = extract_text_from_file(target)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"ERROR: Failed to read input '{target}': {exc}", file=sys.stderr)
        return 2

    report = evaluate_text(text, source=target.name, max_tokens=args.max_tokens)

    if args.format == "text":
        rendered = format_text(report)
    elif args.format == "md":
        rendered = format_markdown(report)
    elif args.format == "json":
        rendered = format_json(report)
    else:
        rendered = format_html(report)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.format} report to {out_path} (score={report.score}/100, findings={len(report.findings)})")
    else:
        sys.stdout.write(rendered)

    return 1 if should_fail(report.findings, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
