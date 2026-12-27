# Changelog — YouraLabs

All notable changes to `prompt-eval-guard` are documented in this file.

## [1.0.0] — 2026-12-27

### Added
- Clean-slate, 100% YouraLabs-original MIT release (`Copyright (c) 2026 YouraLabs`).
- Lean cross-harness `SKILL.md` (<8 KB, `network_access: none`) supporting Claude Code, Antigravity, Cursor, Codex CLI, Gemini CLI, and DeepSeek harnesses.
- Zero-dependency Python 3.9+ scanner `scripts/eval_prompt.py` supporting `.md`, `.txt`, and `.json` inputs with deterministic `chars/4` token estimation and word/line/char metrics.
- Ten rule checks (`PEG-001` through `PEG-010`) spanning `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, and `INFO` severities with a balanced 100-point penalty scale.
- Four output modes: `text`, `md`, `json`, and self-contained offline light-mode `html` dashboard.
- CLI flags: `--format`, `--out`, `--max-tokens`, and `--fail-on`.
- Reference guides: `references/eval-rubric.md` and `references/anti-slop-patterns.md`.
- Sample baselines: `assets/sample_weak_prompt.md` and `assets/sample_strong_prompt.md` (`100/100`, `0` flags).
- Unittest suite `tests/test_eval_prompt.py` covering all 10 rules, token estimator, baselines, all 4 formats, JSON parsing, `--out`, `--max-tokens`, and `--fail-on`.
