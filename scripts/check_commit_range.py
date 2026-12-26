"""Check every commit in a revision range for forbidden attribution trailers."""

import subprocess
import sys

from check_commit_msg import find_violations


def main() -> int:
    """Inspect all commit messages in the supplied Git revision range."""
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <revision-range>", file=sys.stderr)
        return 2

    revision_range = sys.argv[1]
    try:
        commits_result = subprocess.run(
            ["git", "rev-list", "--reverse", revision_range],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except subprocess.CalledProcessError as error:
        print(f"Unable to list commits in range {revision_range!r}:", file=sys.stderr)
        print(error.stderr, file=sys.stderr, end="")
        return 2

    commits = commits_result.stdout.splitlines()
    failure_count = 0
    for commit in commits:
        try:
            message_result = subprocess.run(
                ["git", "show", "-s", "--format=%B", commit],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except subprocess.CalledProcessError as error:
            print(f"Unable to read commit {commit}:", file=sys.stderr)
            print(error.stderr, file=sys.stderr, end="")
            return 2

        violations = find_violations(message_result.stdout)
        if violations:
            failure_count += 1
            for line_number, line, reason in violations:
                print(f"{commit}: line {line_number} ({reason}): {line}")

    print(f"checked: {len(commits)}, failed: {failure_count}")
    return 1 if failure_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
