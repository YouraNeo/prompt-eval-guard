# Prompt Eval Guard (`YouraLabs`)

Offline, zero-dependency prompt specification, system prompt, and agent output auditor built by **YouraLabs**.
Scores prompts and outputs from `0-100` across 10 deterministic anti-slop and reliability rules (`PEG-001` to `PEG-010`) using Python 3.9+ standard library only.

- **License:** MIT (`Copyright (c) 2026 YouraLabs`)
- **Network access:** None (100% local, offline)
- **Compatibility:** Claude Code, Antigravity, Cursor, Codex CLI, Gemini CLI, DeepSeek harnesses
- **Dependencies:** Python 3.9+ standard library only

## Quick Start

```bash
# Compact terminal summary (default)
python scripts/eval_prompt.py assets/sample_weak_prompt.md

# Structured Markdown report
python scripts/eval_prompt.py assets/sample_weak_prompt.md --format md

# Machine-readable JSON output
python scripts/eval_prompt.py assets/sample_weak_prompt.md --format json

# Self-contained offline light-mode HTML dashboard
python scripts/eval_prompt.py assets/sample_weak_prompt.md --format html --out eval-report.html

# Enforce CI quality gate with custom token budget
python scripts/eval_prompt.py assets/sample_strong_prompt.md --max-tokens 4000 --fail-on medium
```

## CLI Options

| Flag | Description |
|------|-------------|
| `path` | Input prompt or output file (`.md`, `.txt`, or `.json`) |
| `--format` | Output format: `text` (default), `md`, `json`, or `html` |
| `--out` | Write UTF-8 report to a file path instead of stdout |
| `--max-tokens` | Maximum estimated token budget before triggering `PEG-007` (default: `4000`) |
| `--fail-on` | Exit with code `1` if any finding meets/exceeds `critical`, `high`, `medium`, `low`, or `info` |

## Rule Matrix (`PEG-001` to `PEG-010`)

| Rule | Severity | Penalty | Check |
|------|----------|---------|-------|
| `PEG-001` | `CRITICAL` | -20 | Missing objective or clear goal statement |
| `PEG-002` | `HIGH` | -15 | Missing explicit output schema or format |
| `PEG-003` | `HIGH` | -15 | Missing constraints or scope boundaries |
| `PEG-004` | `MEDIUM` | -8 | Vague buzzword fluff density |
| `PEG-005` | `HIGH` | -12 | Missing grounding or evidence rule |
| `PEG-006` | `MEDIUM` | -8 | Missing edge-case or fallback instruction |
| `PEG-007` | `HIGH` | -10 | Oversized prompt exceeding token budget (`>4000` tokens default) |
| `PEG-008` | `LOW` | -4 | Duplicate instruction lines |
| `PEG-009` | `MEDIUM` | -6 | Missing verification or eval criteria |
| `PEG-010` | `INFO` | -2 | Missing role or audience context |

Total penalty pool equals `100`, producing a deterministic `0-100` Eval Score.

## Repository Layout

```text
prompt-eval-guard/
├── LICENSE
├── .gitignore
├── README.md
├── CHANGELOG-YOURALABS.md
├── SKILL.md
├── assets/
│   ├── sample_weak_prompt.md
│   └── sample_strong_prompt.md
├── references/
│   ├── eval-rubric.md
│   └── anti-slop-patterns.md
├── scripts/
│   └── eval_prompt.py
└── tests/
    └── test_eval_prompt.py
```

## Verification

```bash
python -m py_compile scripts/eval_prompt.py tests/test_eval_prompt.py
python -m unittest discover -s tests -v
```
