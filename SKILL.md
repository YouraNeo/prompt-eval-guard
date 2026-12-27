---
name: prompt-eval-guard
description: >-
  Audit prompt specs, system prompts, and agent outputs (.md, .txt, .json) with
  a zero-dependency local Python scanner. Estimates token budgets, flags missing
  objectives, schemas, constraints, grounding rules, fallbacks, eval criteria,
  role context, duplicate lines, and vague buzzword fluff across PEG-001 through
  PEG-010, and outputs text, Markdown, JSON, or an offline HTML dashboard.
license: MIT
author: YouraLabs
version: 1.0.0
compatibility:
  - claude-code
  - antigravity
  - cursor
  - codex-cli
  - gemini-cli
  - deepseek
network_access: none
---

# Prompt Eval Guard (`YouraLabs`)

Offline, zero-dependency prompt specification, system prompt, and agent output auditor.
Runs locally with Python 3.9+ standard library only -- **zero network calls**, **zero third-party installs**, and **deterministic `0-100` scoring**.

## When to Activate

- Reviewing a system prompt, agent instruction, or task spec (`.md`, `.txt`, `.json`) before shipping.
- Auditing bloated or inconsistent LLM outputs for missing grounding, vague fluff, or brittle formatting.
- Enforcing prompt token budgets and anti-slop quality gates in local workflows or CI.
- Rewriting weak prompts into crisp, testable, structured specifications.

## Core Workflow

1. **Run the deterministic prompt evaluator:**
   ```bash
   python scripts/eval_prompt.py <prompt.md|spec.txt|payload.json> --format md
   ```
   Useful flags:
   - `--format text` (compact ASCII-safe summary, default)
   - `--format md` (executive summary, metrics table, findings, remediation)
   - `--format json` (machine-readable payload for agents and CI)
   - `--format html --out eval-report.html` (self-contained offline light-mode dashboard)
   - `--out <file>` (write UTF-8 report to disk instead of stdout)
   - `--max-tokens <n>` (override token budget threshold, default `4000`)
   - `--fail-on critical|high|medium|low|info` (exit `1` when threshold is met or exceeded)

2. **Triage findings by severity (`CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW` -> `INFO`):**
   - Load `references/eval-rubric.md` for the 10-point scoring criteria and remediation patterns.
   - Load `references/anti-slop-patterns.md` for concise fixes that remove buzzword fluff, ungrounded claims, and brittle output formats.

3. **Patch the prompt and re-verify `100/100`:**
   ```bash
   python scripts/eval_prompt.py <prompt.md> --max-tokens 4000 --fail-on info
   ```
   Report before/after Eval Score (`0-100`), grade, estimated token count (`chars/4`), and resolved rule IDs.

## Rule Set (`PEG-001` to `PEG-010`)

| Rule | Severity | Penalty | Check |
|------|----------|---------|-------|
| `PEG-001` | `CRITICAL` | -20 | Missing objective or goal statement |
| `PEG-002` | `HIGH` | -15 | Missing explicit output schema or format |
| `PEG-003` | `HIGH` | -15 | Missing constraints or scope boundaries |
| `PEG-004` | `MEDIUM` | -8 | Vague buzzword fluff density |
| `PEG-005` | `HIGH` | -12 | Missing grounding or evidence rule |
| `PEG-006` | `MEDIUM` | -8 | Missing edge-case or fallback instruction |
| `PEG-007` | `HIGH` | -10 | Oversized prompt exceeding token budget (`>4000` tokens default) |
| `PEG-008` | `LOW` | -4 | Duplicate instruction lines |
| `PEG-009` | `MEDIUM` | -6 | Missing verification or eval criteria |
| `PEG-010` | `INFO` | -2 | Missing role or audience context |

## Output Quality Rules

- Always report verified metrics from the input: estimated tokens (`chars/4` heuristic), word count, line count, character count, and exact rule IDs triggered.
- Treat `chars/4` as an approximation, never as an exact model tokenizer count.
- Separate concrete prompt defects from stylistic preferences; fix the highest-severity gaps first.
- Keep rewritten prompts tighter and clearer than the original -- do not add filler to chase rule keywords.

## Safety & Portability

- **Network access:** None (`network_access: none`). All processing runs locally offline.
- **Dependencies:** Python 3.9+ standard library only.
- **Encoding:** Explicit UTF-8 file I/O and ASCII-safe terminal output across Windows, macOS, and Linux.
