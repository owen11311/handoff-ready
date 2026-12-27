import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handoff_ready.core import TEMPLATE, check_text  # noqa: E402

GOOD = """# Handoff

Last verified: 2026-12-27

## Done
- Export finished and verified, result in reports/final.csv

## Next
- After the reviewer confirms, send the summary

## Pitfalls
- The upstream API times out after 30 seconds; retry once, then stop
"""

GOOD_ZH = """# 交接

## 已完成
- 报表已生成

## 下一步
- 等验收

## 坑
- 数据源偶尔断连，不要重复提交
"""


class CheckTextTests(unittest.TestCase):
    def check(self, text):
        return check_text(text, Path("HANDOFF.md"))

    def codes(self, text):
        return [issue.code for issue in self.check(text).issues]

    def test_good_handoff_passes(self):
        report = self.check(GOOD)
        self.assertTrue(report.ok)
        self.assertEqual(report.issues, [])

    def test_chinese_headings_pass(self):
        self.assertTrue(self.check(GOOD_ZH).ok)

    def test_missing_section_is_error(self):
        text = GOOD.replace("## Pitfalls", "## Notes")
        self.assertIn("missing-section", self.codes(text))

    def test_empty_section_is_error(self):
        text = GOOD.replace("- After the reviewer confirms, send the summary\n", "")
        self.assertIn("empty-section", self.codes(text))

    def test_placeholder_section_is_error(self):
        text = GOOD.replace("- After the reviewer confirms, send the summary", "- TODO")
        self.assertIn("placeholder-section", self.codes(text))

    def test_secret_is_flagged_without_echoing_it(self):
        secret = "sk-" + "a" * 32
        report = self.check(GOOD + f"\nkey: {secret}\n")
        self.assertIn("possible-secret", [i.code for i in report.issues])
        self.assertNotIn(secret, " ".join(i.message for i in report.issues))

    def test_broken_local_link_warns(self):
        text = GOOD.replace("reports/final.csv", "[result](reports/missing.csv)")
        report = self.check(text)
        self.assertTrue(report.ok)
        self.assertIn("broken-local-link", [i.code for i in report.issues])

    def test_external_link_is_ignored(self):
        text = GOOD + "\n[docs](https://example.com/docs)\n"
        self.assertEqual(self.check(text).issues, [])

    def test_unfilled_template_fails(self):
        # The generated template must not pass its own check.
        self.assertIn("placeholder-section", self.codes(TEMPLATE))

    def test_japanese_headings_pass(self):
        text = (
            "# 引き継ぎ\n\n## 完了\n- レポート生成済み\n\n"
            "## 次のステップ\n- レビュー待ち\n\n"
            "## 注意点\n- APIは30秒でタイムアウトする\n"
        )
        self.assertTrue(self.check(text).ok)

    def test_headings_inside_code_fence_do_not_count(self):
        text = (
            "# Handoff\n\n```markdown\n## Done\n- example only\n"
            "## Next\n- example only\n## Pitfalls\n- example only\n```\n"
        )
        self.assertIn("missing-section", self.codes(text))

    def test_links_inside_code_fence_are_ignored(self):
        text = GOOD + "\n```\n[example](missing/file.md)\n```\n"
        self.assertEqual(self.check(text).issues, [])

    def test_more_secret_shapes_are_flagged(self):
        samples = [
            "token: xoxb-1234567890-abcdefghij",
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz0123456789",
            "api_key = abcdefghijklmnopqrstuvwxyz012345",
        ]
        for sample in samples:
            with self.subTest(sample=sample.split()[0]):
                self.assertIn("possible-secret", self.codes(GOOD + "\n" + sample + "\n"))

    def test_max_lines_is_configurable(self):
        report = check_text(GOOD, Path("HANDOFF.md"), max_lines=5)
        self.assertIn("too-long", [i.code for i in report.issues])
        report = check_text(GOOD, Path("HANDOFF.md"), max_lines=0)
        self.assertNotIn("too-long", [i.code for i in report.issues])


if __name__ == "__main__":
    unittest.main()



class FreshnessTests(unittest.TestCase):
    def test_stale_form_warns_but_passes(self):
        text = "# H\n\n## Done\n- shipped it\n\n## Next\n- do the thing\n\n## Pitfalls\n- none known\n"
        report = check_text(text, Path("h.md"))
        codes = {i.code for i in report.warnings}
        self.assertTrue({"no-date", "done-no-evidence", "next-no-condition"} <= codes)
        self.assertTrue(report.ok)

    def test_fresh_form_is_quiet(self):
        text = ("# H\n\nLast verified: 2026-12-27\n\n## Done\n- shipped, tests pass\n\n"
                "## Next\n- if CI is green, tag the release\n\n## Pitfalls\n- none known\n")
        self.assertEqual(check_text(text, Path("h.md")).issues, [])

    def test_freshness_can_be_disabled(self):
        text = "# H\n\n## Done\n- shipped it\n\n## Next\n- do the thing\n\n## Pitfalls\n- none\n"
        self.assertEqual(check_text(text, Path("h.md"), freshness=False).issues, [])


class ClueTests(unittest.TestCase):
    def test_clues_shown_verbatim(self):
        text = ("# H\n\nLast verified: 2026-12-27\n\n## Done\n- shipped, tests pass\n\n"
                "## Next\n- if CI is green, tag it\n\n## Pitfalls\n- none\n")
        report = check_text(text, Path("h.md"))
        kinds = {c.kind: c.text for c in report.clues}
        self.assertIn("2026-12-27", kinds["date"])
        self.assertEqual(kinds["done-evidence"], "shipped, tests pass")
        self.assertEqual(kinds["next-condition"], "if CI is green, tag it")
        self.assertEqual(report.issues, [])

    def test_no_clues_when_freshness_off(self):
        report = check_text(GOOD, Path("h.md"), freshness=False)
        self.assertEqual(report.clues, [])
