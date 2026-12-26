import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handoff_ready.core import check_text  # noqa: E402

GOOD = """# Handoff

## Done
- Export finished, result in reports/final.csv

## Next
- Send the summary to the reviewer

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
        text = GOOD.replace("- Send the summary to the reviewer\n", "")
        self.assertIn("empty-section", self.codes(text))

    def test_placeholder_section_is_error(self):
        text = GOOD.replace("- Send the summary to the reviewer", "- TODO")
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


if __name__ == "__main__":
    unittest.main()
