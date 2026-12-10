"""Fail if any Python line in the repo is longer than 100 characters.

The limit keeps code readable side by side and in a GitHub diff without scrolling.
Run it from anywhere: python scripts/check_line_length.py
"""

import pathlib
import sys

LIMIT = 100
ROOT = pathlib.Path(__file__).resolve().parent.parent


def long_lines(root: pathlib.Path, limit: int = LIMIT) -> list[str]:
    """Return 'path:line: N characters' for every .py line over the limit."""
    problems = []
    for path in sorted(root.rglob("*.py")):
        # Skip hidden folders (.git, .venv) and caches: they are not the repo's code.
        relative = path.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            if len(line) > limit:
                problems.append(f"{relative.as_posix()}:{number}: {len(line)} characters")
    return problems


def main() -> int:
    problems = long_lines(ROOT)
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} line(s) over {LIMIT} characters; please wrap them.")
        return 1
    print(f"All Python lines are {LIMIT} characters or less.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
