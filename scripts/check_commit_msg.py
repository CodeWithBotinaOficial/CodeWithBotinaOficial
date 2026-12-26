"""Check a commit message for forbidden attribution trailers."""

import re
import sys
from pathlib import Path

_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "Co-authored-by trailer",
        re.compile(r"^\s*co-authored-by\s*:", re.IGNORECASE),
    ),
    (
        "malformed Co-authored-by trailer",
        re.compile(r"^\s*co-authored-by\b", re.IGNORECASE),
    ),
    (
        "AI Signed-off-by trailer",
        re.compile(
            r"^\s*signed-off-by\s*:.*\b(copilot|claude|anthropic|openai|gemini|chatgpt|codex)\b",
            re.IGNORECASE,
        ),
    ),
)


def find_violations(message_text: str) -> list[tuple[int, str, str]]:
    """Return forbidden trailer lines as (line number, line, reason) tuples."""
    violations: list[tuple[int, str, str]] = []
    for line_number, line in enumerate(message_text.splitlines(), start=1):
        if line.startswith("#"):
            continue
        for reason, pattern in _FORBIDDEN_PATTERNS:
            if pattern.match(line):
                violations.append((line_number, line, reason))
                break
    return violations


def main() -> int:
    """Read the commit message file and report forbidden trailers."""
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} <commit-message-file>", file=sys.stderr)
        return 2

    message_path = Path(sys.argv[1])
    try:
        message_text = message_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Unable to read commit message file {message_path}: {error}", file=sys.stderr)
        return 2

    violations = find_violations(message_text)
    if not violations:
        return 0

    print("ERROR: forbidden commit message trailer(s) detected:", file=sys.stderr)
    for line_number, line, reason in violations:
        print(f"  line {line_number} ({reason}): {line}", file=sys.stderr)
    print(
        "Commits must not contain Co-authored-by: or AI attribution trailers. "
        "Rewrite the commit message without these trailers.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
