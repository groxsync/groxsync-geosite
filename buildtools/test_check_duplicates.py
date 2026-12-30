"""Проверки команды на временных категориях без обращений к сети."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECKER = Path(__file__).with_name("check_duplicates.py").resolve()


class DuplicateCheckTests(unittest.TestCase):
    def check(self, *, allowed=None, **categories):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "data"
            data.mkdir()
            allowlist = Path(root) / "buildtools" / "allowed_overlaps.json"
            allowlist.parent.mkdir()
            allowlist.write_text(json.dumps(allowed or {}), encoding="utf-8")
            for name, rules in categories.items():
                (data / name).write_text(rules, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(CHECKER)],
                cwd=root, capture_output=True, text=True, encoding="utf-8",
                env={**os.environ, "GITHUB_ACTIONS": "true"},
            )
            for name, rules in categories.items():
                self.assertEqual((data / name).read_text(encoding="utf-8"), rules)
            return result

    def test_exact_duplicate_reports_both_lines(self):
        result = self.check(apple="# Сервис\ndomain:example.com # один\n\ndomain:EXAMPLE.com\n")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("data/apple:4", result.stdout)
        self.assertIn("data/apple:2", result.stdout)

    def test_domain_covers_children_and_same_full_in_any_order(self):
        result = self.check(games=(
            "full:example.com\ndomain:api.example.com\n"
            "domain:example.com\nfull:cdn.api.example.com\n"
        ))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.count("data/games:3 "), 3)
        for number in (1, 2, 4):
            self.assertIn(f"data/games:{number} ", result.stdout)

    def test_categories_labels_types_and_attributes_stay_separate(self):
        result = self.check(
            a="domain:example.com\nfull:notexample.com\nfull:example.org\n"
              "domain:api.example.org\ndomain:api.example.com @ads\n"
              "keyword:example.com\nregexp:^EXAMPLE$\nregexp:^example$\n",
            b="domain:example.com\n",
            allowed={"domain:example.com": ["a", "b"]},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_comments_and_bare_names_do_not_hide_duplicates(self):
        result = self.check(sample=(
            "// Заголовок\nfull:a.example // заметка\nfull:a.example\n"
            "example.org\nexample.org\n"
            "keyword:word\nkeyword:word\nregexp:^one//two$\nregexp:^one//two$\n"
        ))
        self.assertEqual(result.returncode, 1, result.stderr)
        for number in (3, 5, 7, 9):
            self.assertIn(f"data/sample:{number} ", result.stdout)

    def test_bare_name_is_not_a_suffix_and_slashes_in_regexp_are_significant(self):
        result = self.check(sample=(
            "example.org\ndomain:example.org\nexample.net\nfull:cdn.example.net\n"
            "regexp:^one//foo$\nregexp:^one//bar$\n"
        ))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_new_overlap_warns_without_blocking_a_release(self):
        result = self.check(a="domain:example.org\n", b="# Комментарий\ndomain:EXAMPLE.org\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("::warning::", result.stdout)
        self.assertIn("domain:example.org", result.stdout)
        self.assertIn("data/a:1", result.stdout)
        self.assertIn("data/b:2", result.stdout)

    def test_allowed_overlap_is_specific_to_rule_and_categories(self):
        rule = "domain:example.org"
        allowed = {rule: ["b", "a"]}
        result = self.check(allowed=allowed, a=rule, b=rule)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("::warning::", result.stdout)
        for data in (dict(a=rule, b=rule, c=rule), dict(a=rule, c=rule), dict(a=rule)):
            with self.subTest(data=data):
                result = self.check(allowed=allowed, **data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("::warning::", result.stdout)
                self.assertIn(rule, result.stdout)

    def test_mobile_direct_conflicts_warn_without_stopping_the_build(self):
        for direct, first in (
            ({"ip-checkers": "domain:ip.example.com"}, {"github": "domain:example.com"}),
            ({"steam": "domain:game.test"}, {"youtube": "full:cdn.game.test"}),
            ({"steam": "domain:game.test @extra"}, {"github": "domain:game.test"}),
            ({"origin": "full:game.test"}, {"telegram": "full:game.test @extra"}),
            ({"faceit": "full:app.game.test"}, {"category-ads": "domain:game.test"}),
        ):
            with self.subTest(direct=direct, first=first):
                result = self.check(**direct, **first)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("::warning::", result.stdout)
                for category in {**direct, **first}:
                    self.assertIn(f"data/{category}:1", result.stdout)

    def test_mobile_direct_rules_distinguish_full_and_suffix(self):
        result = self.check(steam="domain:game.example.org", github="full:example.org")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("::warning::", result.stdout)

    def test_local_duplicate_still_fails_with_an_overlap(self):
        result = self.check(a="domain:test.org\ndomain:abc.test.org", b="domain:test.org")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("::warning::", result.stdout)
        self.assertIn("data/a:2", result.stdout)
