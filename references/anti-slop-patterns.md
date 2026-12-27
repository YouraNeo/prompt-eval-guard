# Anti-Slop Patterns Guide

Concise reference for stripping fluff, ungrounded claims, and brittle formatting out of prompts and LLM outputs.

## 1. Replace Buzzword Fluff with Testable Criteria

| Slop phrase | Better concrete wording |
|-------------|-------------------------|
| "Create a world-class summary" | "Write a 5-bullet summary under 120 words with exact metrics" |
| "Use cutting-edge best practices" | "Follow Python 3.9+ stdlib typing and PEP 8 conventions" |
| "Deliver a seamless, holistic view" | "Return three sections: Summary, Risks, and Next Actions" |
| "Leverage synergy across insights" | "List each overlap between findings A and B in a 2-column table" |
| "Make it game-changing and innovative" | "Propose 2 testable changes with estimated effort and risk" |

## 2. Eliminate Missing Constraints

Weak prompts tell the model what to include, but forget what to forbid:
- **Length cap:** "Maximum 250 words" or "Return at most 5 bullets."
- **Scope boundary:** "Do not modify files outside `src/`."
- **Tone limit:** "Use neutral, technical language; omit filler openings."
- **Tool limit:** "Read-only inspection; do not run mutating commands."

## 3. Anchor Every Claim to Evidence

Ungrounded prompts produce confident fiction. Add explicit grounding rules:
- "Only reference facts present in `<input>`."
- "Separate verified facts from assumptions in distinct labeled lines."
- "When data is absent, output `N/A` or `UNKNOWN` instead of estimating."
- "Quote exact field names, line numbers, or identifiers for every finding."

## 4. Fix Brittle Output Formatting

Prose-only format instructions break downstream parsing:
- Use explicit Markdown section headings or a strict JSON object with named keys.
- Specify field types (`string`, `integer`, `array`) and allowed enum values.
- Prohibit conversational preamble when output goes straight into a parser.

## 5. Always Define a Fallback Path

Happy-path prompts hallucinate on empty or messy inputs:
- Missing field -> list missing field names and ask for them.
- Ambiguous request -> state up to 2 clarifying options instead of assuming.
- Invalid file/JSON -> emit a concise error code and reason; do not fabricate data.

## 6. Trim Prompt Bloat

- Delete duplicate instruction lines after merging edits.
- Keep system prompts lean (well under `4000` estimated tokens); push long examples into external reference files.
- Prefer short bulleted rules over long motivational paragraphs.
