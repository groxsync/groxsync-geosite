"""Проверка исключения для сервиса проверки IP на GitHub Pages."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class XrayPreparationTests(unittest.TestCase):
    def test_only_the_ip_checker_is_excluded_from_github_pages(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "community" / "data"
            data.mkdir(parents=True)
            github = data / "github"
            github.write_text("domain:github.com\ndomain:github.io\n", encoding="utf-8")
            (data / "ip-checkers").write_text("domain:abrahamjuliot.github.io\n", encoding="utf-8")
            script = Path(__file__).with_name("prepare_xray.py").resolve()
            result = subprocess.run([sys.executable, "-B", str(script)], cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            other, pattern = github.read_text(encoding="utf-8").splitlines()
            self.assertEqual(other, "domain:github.com")
            self.assertTrue(pattern.startswith("regexp:"))
            matcher = re.compile(pattern.removeprefix("regexp:"))
            for name in ("github.io", "test.github.io", "a.b.github.io",
                         "abrahamjulio.github.io", "abrahamjuliot2.github.io",
                         "abrahamjuliox.github.io", "abrahamjuliot.other.github.io"):
                self.assertIsNotNone(matcher.search(name), name)
            for name in ("abrahamjuliot.github.io", "sub.abrahamjuliot.github.io",
                         "github.io.example.com", "notgithub.io"):
                self.assertIsNone(matcher.search(name), name)

    def test_removing_either_side_of_the_exception_is_allowed(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "community" / "data"
            data.mkdir(parents=True)
            script = Path(__file__).with_name("prepare_xray.py").resolve()
            for site, checker in (("domain:github.io", "domain:ip.example"),
                                  ("domain:github.com", "domain:abrahamjuliot.github.io")):
                with self.subTest(site=site):
                    (data / "github").write_text(site, encoding="utf-8")
                    (data / "ip-checkers").write_text(checker, encoding="utf-8")
                    result = subprocess.run([sys.executable, "-B", str(script)], cwd=root, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((data / "github").read_text(encoding="utf-8"), site)
