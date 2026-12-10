"""Tests for scripts/check_line_length.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_line_length  # noqa: E402


class LongLinesTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_a_line_of_exactly_the_limit_passes(self) -> None:
        self.write("ok.py", "x" * 100 + "\n")
        self.assertEqual(check_line_length.long_lines(self.root), [])

    def test_one_character_over_is_reported_with_its_place(self) -> None:
        self.write("pkg/bad.py", "short\n" + "y" * 101 + "\n")
        self.assertEqual(check_line_length.long_lines(self.root),
                         ["pkg/bad.py:2: 101 characters"])

    def test_hidden_folders_are_skipped(self) -> None:
        self.write(".venv/lib.py", "z" * 150 + "\n")
        self.assertEqual(check_line_length.long_lines(self.root), [])

    def test_the_repo_itself_passes(self) -> None:
        self.assertEqual(check_line_length.long_lines(ROOT), [])


if __name__ == "__main__":
    unittest.main()
