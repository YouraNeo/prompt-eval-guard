# LLM Eval & Anti-Slop Scoring Rubric (`PEG-001` to `PEG-010`)

This rubric defines the 10-point deterministic evaluation used by `scripts/eval_prompt.py`. Every rule maps to a concrete failure mode in production LLM prompts and agent specs.

Total penalty pool: `100` points. Score formula: `max(0, 100 - sum(penalties))`.

## Grade Scale

| Score | Grade | Meaning |
|-------|-------|---------|
| `90-100` | `A` | Production-ready prompt with clear contract, grounding, and verification |
| `80-89` | `B` | Solid baseline with minor gaps to tighten before wide rollout |
| `70-79` | `C` | Usable draft but vulnerable to drift, fluff, or edge-case errors |
| `60-69` | `D` | Weak specification likely to produce inconsistent output |
| `0-59` | `F` | High-risk prompt; rewrite core objective, format, and constraints first |

## Rule Criteria

### `PEG-001` — Objective / Goal (`CRITICAL`, -20)
- **Pass:** States a clear, measurable outcome using explicit task framing (`Objective:`, `Goal:`, `Task:`, `Your job is to...`).
- **Fail:** Leaves the model guessing what success looks like or only lists vague topic words.
- **Fix:** Add a one-sentence objective describing the exact deliverable and decision it supports.

### `PEG-002` — Output Schema / Format (`HIGH`, -15)
- **Pass:** Specifies structure (JSON keys, Markdown table/sections, YAML, CSV, numbered list, or exact field template).
- **Fail:** Says "respond clearly" or "write a summary" with no structural contract.
- **Fix:** Provide exact required headings, JSON schema, or column names.

### `PEG-003` — Constraints / Boundaries (`HIGH`, -15)
- **Pass:** States explicit limits (`Must not`, `Do not`, `Never`, `Only`, max length, prohibited actions, scope exclusions).
- **Fail:** Open-ended prompt that invites scope creep, verbosity, or unsafe actions.
- **Fix:** Add 3-5 short bulleted constraints covering length, scope, and forbidden behaviors.

### `PEG-004` — Vague Buzzword Fluff Density (`MEDIUM`, -8)
- **Pass:** Concrete, testable nouns and verbs; low marketing buzzword count.
- **Fail:** Heavy density of filler terms (`world-class`, `best-in-class`, `cutting-edge`, `synergy`, `game-changing`, `revolutionary`, `seamless`, `leverage`, `delve`, `holistic`, etc.).
- **Fix:** Replace each buzzword with a measurable requirement or delete it.

### `PEG-005` — Grounding / Evidence Rule (`HIGH`, -12)
- **Pass:** Instructs the model to cite sources, rely only on provided context, avoid inventing facts, or separate evidence from assumptions.
- **Fail:** No instruction anchoring claims to verified inputs.
- **Fix:** Add: "Base every claim only on the provided input. Mark missing facts as `UNKNOWN`; do not invent metrics or citations."

### `PEG-006` — Edge-Case / Fallback Instruction (`MEDIUM`, -8)
- **Pass:** Defines behavior when input is missing, ambiguous, empty, invalid, conflicting, or out of scope.
- **Fail:** Assumes perfect happy-path input every time.
- **Fix:** Add a short fallback rule (for example, "If required input is missing or ambiguous, list the missing fields and stop instead of guessing.").

### `PEG-007` — Token Budget (`HIGH`, -10)
- **Pass:** Estimated tokens (`chars/4` heuristic) are at or below `--max-tokens` (default `4000`).
- **Fail:** Oversized prompt exceeding `--max-tokens`, wasting context and increasing instruction drift.
- **Fix:** Move static reference tables out of the system prompt, remove repetition, and keep only active rules.

### `PEG-008` — Duplicate Instruction Lines (`LOW`, -4)
- **Pass:** Every non-trivial instruction line is unique.
- **Fail:** Identical normalized lines (20+ chars) appear more than once, inflating tokens and creating conflicting edits later.
- **Fix:** Deduplicate repeated lines and keep a single canonical rule.

### `PEG-009` — Verification / Eval Criteria (`MEDIUM`, -6)
- **Pass:** Includes acceptance criteria, a self-check step, rubric, or pass/fail validation rule before finalizing output.
- **Fail:** Generates output with zero quality gate or check.
- **Fix:** Add a 2-3 item checklist the model must verify before responding (schema valid, facts grounded, length within limit).

### `PEG-010` — Role / Audience Context (`INFO`, -2)
- **Pass:** Identifies either the assistant role/persona or the target reader/audience.
- **Fail:** Omits who is speaking and who will consume the output.
- **Fix:** Add one concise line naming the role and audience (for example, "Audience: backend engineers reviewing a PR.").
