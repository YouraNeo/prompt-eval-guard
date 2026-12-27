import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = SKILL_ROOT / "scripts" / "eval_prompt.py"
ASSETS_DIR = SKILL_ROOT / "assets"

sys.path.insert(0, str(SKILL_ROOT / "scripts"))
import eval_prompt  # noqa: E402


STRONG_BASE = (ASSETS_DIR / "sample_strong_prompt.md").read_text(encoding="utf-8")


class TestEvalPrompt(unittest.TestCase):
    def test_strong_baseline_scores_100_with_zero_flags(self) -> None:
        report = eval_prompt.evaluate_text(STRONG_BASE, source="sample_strong_prompt.md")
        self.assertEqual(report.score, 100)
        self.assertEqual(report.grade, "A")
        self.assertEqual(len(report.findings), 0)
        self.assertEqual(len(report.passed_rules), 10)

    def test_weak_sample_triggers_multiple_severities(self) -> None:
        weak = (ASSETS_DIR / "sample_weak_prompt.md").read_text(encoding="utf-8")
        report = eval_prompt.evaluate_text(weak, source="sample_weak_prompt.md")
        ids = {f.rule_id for f in report.findings}
        self.assertIn("PEG-001", ids)
        self.assertIn("PEG-002", ids)
        self.assertIn("PEG-003", ids)
        self.assertIn("PEG-004", ids)
        self.assertIn("PEG-005", ids)
        self.assertIn("PEG-006", ids)
        self.assertIn("PEG-008", ids)
        self.assertIn("PEG-009", ids)
        self.assertIn("PEG-010", ids)
        self.assertLess(report.score, 30)

    def test_token_estimator_chars_over_four(self) -> None:
        self.assertEqual(eval_prompt.estimate_tokens(""), 0)
        self.assertEqual(eval_prompt.estimate_tokens("hi"), 1)
        self.assertEqual(eval_prompt.estimate_tokens("a" * 400), 100)
        self.assertEqual(eval_prompt.estimate_tokens("a" * 16004), 4001)

    def test_each_rule_triggers_independently(self) -> None:
        minimal = "Write something nice about clouds."
        r_min = eval_prompt.evaluate_text(minimal)
        ids = {f.rule_id for f in r_min.findings}
        for rule_id in ("PEG-001", "PEG-002", "PEG-003", "PEG-005", "PEG-006", "PEG-009", "PEG-010"):
            self.assertIn(rule_id, ids, f"Expected {rule_id} to trigger on minimal prompt")

        # PEG-004: buzzword fluff
        r_buzz = eval_prompt.evaluate_text(
            STRONG_BASE + "\nDeliver a world-class, best-in-class, cutting-edge synergy plan.\n"
        )
        self.assertIn("PEG-004", {f.rule_id for f in r_buzz.findings})

        # PEG-007: oversized prompt (>4000 estimated tokens)
        r_big = eval_prompt.evaluate_text(STRONG_BASE + "\n" + ("word " * 3500))
        self.assertIn("PEG-007", {f.rule_id for f in r_big.findings})

        # PEG-008: duplicate instruction lines
        dup_line = "Keep every sentence direct, factual, and easy to verify."
        r_dup = eval_prompt.evaluate_text(STRONG_BASE + f"\n{dup_line}\n{dup_line}\n")
        self.assertIn("PEG-008", {f.rule_id for f in r_dup.findings})

    def test_custom_max_tokens(self) -> None:
        report_tight = eval_prompt.evaluate_text(STRONG_BASE, max_tokens=50)
        self.assertIn("PEG-007", {f.rule_id for f in report_tight.findings})
        report_ok = eval_prompt.evaluate_text(STRONG_BASE, max_tokens=4000)
        self.assertNotIn("PEG-007", {f.rule_id for f in report_ok.findings})

    def test_json_input_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "spec.json"
            p.write_text(json.dumps({"system_prompt": STRONG_BASE}), encoding="utf-8")
            extracted = eval_prompt.extract_text_from_file(p)
            report = eval_prompt.evaluate_text(extracted, source=p.name)
            self.assertEqual(report.score, 100)

    def test_all_four_formats(self) -> None:
        weak = (ASSETS_DIR / "sample_weak_prompt.md").read_text(encoding="utf-8")
        report = eval_prompt.evaluate_text(weak, source="sample_weak_prompt.md")

        txt = eval_prompt.format_text(report)
        self.assertIn("PROMPT EVAL GUARD", txt)
        self.assertTrue(txt.isascii(), "Text output must remain ASCII-safe")

        md = eval_prompt.format_markdown(report)
        self.assertIn("# Prompt Eval Guard Report", md)
        self.assertIn("| Rule | Severity |", md)

        raw_json = eval_prompt.format_json(report)
        parsed = json.loads(raw_json)
        self.assertEqual(parsed["score"], report.score)
        self.assertEqual(parsed["finding_count"], len(report.findings))

        html_out = eval_prompt.format_html(report)
        self.assertIn("<!DOCTYPE html>", html_out)
        self.assertIn("Prompt &amp; Output Audit Dashboard", html_out)
        self.assertNotIn("http://", html_out)
        self.assertNotIn("https://", html_out)

    def test_cli_out_and_fail_on(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "report.html"
            proc_fail = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    str(ASSETS_DIR / "sample_weak_prompt.md"),
                    "--format",
                    "html",
                    "--out",
                    str(out_file),
                    "--fail-on",
                    "high",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_fail.returncode, 1)
            self.assertTrue(out_file.is_file())
            self.assertIn("<!DOCTYPE html>", out_file.read_text(encoding="utf-8"))

            proc_pass = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    str(ASSETS_DIR / "sample_strong_prompt.md"),
                    "--format",
                    "json",
                    "--max-tokens",
                    "4000",
                    "--fail-on",
                    "info",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_pass.returncode, 0)
            payload = json.loads(proc_pass.stdout)
            self.assertEqual(payload["score"], 100)
            self.assertEqual(payload["finding_count"], 0)


if __name__ == "__main__":
    unittest.main()
