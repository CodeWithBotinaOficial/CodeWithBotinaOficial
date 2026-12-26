"""Tests for commit-message attribution policy."""

from check_commit_msg import find_violations


def test_copilot_coauthor_is_rejected() -> None:
    message = (
        "chore: update hooks\n\n"
        "Co-authored-by: Copilot <198982749+Copilot@users.noreply.github.com>"
    )

    assert find_violations(message)


def test_coauthor_without_ai_name_is_rejected() -> None:
    assert find_violations("chore: update hooks\n\nco-authored-by: someone")


def test_malformed_coauthor_is_rejected() -> None:
    assert find_violations("chore: update hooks\n\nCo-authored-by")


def test_ai_signed_off_by_is_rejected() -> None:
    assert find_violations("chore: update hooks\n\nSigned-off-by: Claude <noreply@anthropic.com>")


def test_conventional_commit_message_is_clean() -> None:
    assert not find_violations("chore: add repository guardrails\n\nConfigure lint and tests.")


def test_mid_line_mention_is_clean() -> None:
    assert not find_violations("docs: explain the Co-authored-by policy")


def test_comment_line_is_ignored() -> None:
    assert not find_violations("# Co-authored-by: Copilot <copilot@example.com>")
