"""Generate dynamic public-repository sections in the profile README."""

from __future__ import annotations

import argparse
import html
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import quote, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USERNAME = "CodeWithBotinaOficial"
README_PATH = Path("README.md")
FEATURED_REPOS = [
    "codewithbotina-blog",
    "portfolio-codewithbotina",
    "minecraft-bedrock-server",
    "audio_enhancer",
    "atlas-chat-learning",
    "aetherchat",
]
EXCLUDED_REPOS = {"CodeWithBotinaOficial", ".github"}

PER_PAGE = 100
API_URL = f"https://api.github.com/users/{USERNAME}/repos"
MARKERS = {
    "featured": ("<!-- AUTO:FEATURED:START -->", "<!-- AUTO:FEATURED:END -->"),
    "repos": ("<!-- AUTO:REPOS:START -->", "<!-- AUTO:REPOS:END -->"),
    "stats": ("<!-- AUTO:STATS:START -->", "<!-- AUTO:STATS:END -->"),
}

type Repository = dict[str, object]


class ReadmeUpdateError(Exception):
    """Raised when the README cannot be safely regenerated."""


def create_session(token: str) -> requests.Session:
    """Create an authenticated GitHub session with retries for server errors."""
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "CodeWithBotinaOficial-README-Updater",
        }
    )
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        status=3,
        backoff_factor=0.5,
        status_forcelist=(500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


def _rate_limit_message(response: requests.Response) -> str:
    reset = response.headers.get("X-RateLimit-Reset")
    reset_message = ""
    if reset is not None:
        try:
            reset_at = datetime.fromtimestamp(int(reset), tz=UTC)
        except (OverflowError, OSError, ValueError):
            reset_at = None
        if reset_at is not None:
            reset_message = f" The rate limit resets at {reset_at.isoformat()}."
    return f"GitHub API rate limit exceeded.{reset_message}"


def fetch_repositories(session: requests.Session) -> list[Repository]:
    """Fetch and filter every public, non-fork repository owned by the user."""
    repositories: list[Repository] = []
    page = 1
    while True:
        params: dict[str, str | int] = {
            "type": "owner",
            "per_page": PER_PAGE,
            "page": page,
            "sort": "pushed",
            "direction": "desc",
        }
        try:
            response = session.get(API_URL, params=params, timeout=30)
        except requests.RequestException as error:
            raise ReadmeUpdateError(f"GitHub API request failed: {error}") from error

        if response.status_code == 401:
            raise ReadmeUpdateError("GitHub rejected GH_TOKEN; check that the token is valid.")
        if response.status_code in (403, 429):
            message = ""
            try:
                error_payload = response.json()
                if isinstance(error_payload, dict):
                    api_message = error_payload.get("message")
                    if isinstance(api_message, str):
                        message = api_message.lower()
            except ValueError:
                pass
            if (
                response.status_code == 429
                or response.headers.get("X-RateLimit-Remaining") == "0"
                or "rate limit" in message
            ):
                raise ReadmeUpdateError(_rate_limit_message(response))
            raise ReadmeUpdateError(
                "GitHub rejected GH_TOKEN with HTTP 403; check the token's permissions."
            )
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            raise ReadmeUpdateError(f"GitHub API returned an error: {error}") from error

        try:
            payload = response.json()
        except ValueError as error:
            raise ReadmeUpdateError("GitHub API returned invalid JSON.") from error
        if not isinstance(payload, list):
            raise ReadmeUpdateError("GitHub API response was not a repository list.")
        if any(not isinstance(repository, dict) for repository in payload):
            raise ReadmeUpdateError("GitHub API repository list contained a non-object item.")

        page_repositories: list[Repository] = payload
        repositories.extend(page_repositories)
        if len(page_repositories) < PER_PAGE:
            break
        page += 1

    return filter_repositories(repositories)


def filter_repositories(repositories: Sequence[Repository]) -> list[Repository]:
    """Keep public, owned, non-fork repositories except the configured exclusions."""
    excluded = {name.casefold() for name in EXCLUDED_REPOS}
    return [
        repository
        for repository in repositories
        if (name := _string_value(repository, "name")) is not None
        and name.casefold() not in excluded
        and repository.get("private") is False
        and repository.get("fork") is not True
    ]


def _string_value(repository: Mapping[str, object], key: str) -> str | None:
    value = repository.get(key)
    return value if isinstance(value, str) else None


def _number_value(repository: Mapping[str, object], key: str) -> int:
    value = repository.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _description(repository: Mapping[str, object]) -> str:
    description = _string_value(repository, "description")
    return description if description else "No description provided."


def _safe_html_url(repository: Mapping[str, object]) -> str:
    url = _string_value(repository, "html_url")
    parsed = urlparse(url or "")
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        raise ReadmeUpdateError(
            f"Repository {_string_value(repository, 'name')!r} has an invalid GitHub URL."
        )
    return url or ""


def _format_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _date_for(repository: Mapping[str, object], *, pushed_first: bool = False) -> date | None:
    fields = ("pushed_at", "updated_at") if pushed_first else ("updated_at", "pushed_at")
    for field in fields:
        parsed = _format_date(repository.get(field))
        if parsed is not None:
            return parsed
    return None


def _badge(label: str, value: str, color: str = "informational") -> str:
    badge_url = (
        "https://img.shields.io/badge/"
        f"{quote(label, safe='')}-{quote(value, safe='')}-{quote(color, safe='')}"
    )
    return f'<img alt="{html.escape(label + ": " + value, quote=True)}" src="{badge_url}"/>'


def _html_topics(repository: Mapping[str, object]) -> str:
    topics = repository.get("topics")
    if not isinstance(topics, list):
        return ""
    badges = [
        _badge("Topic", topic, "blue") for topic in topics if isinstance(topic, str) and topic
    ]
    return f"<p>{' '.join(badges)}</p>" if badges else ""


def _featured_card(repository: Repository) -> str:
    name = _string_value(repository, "name") or "Unknown repository"
    url = html.escape(_safe_html_url(repository), quote=True)
    description = html.escape(_description(repository), quote=True)
    language = _string_value(repository, "language") or "Not specified"
    badges = [
        _badge("Language", language, "blue"),
        _badge("Stars", str(_number_value(repository, "stargazers_count")), "yellow"),
        _badge("Forks", str(_number_value(repository, "forks_count")), "success"),
    ]

    license_info = repository.get("license")
    if isinstance(license_info, dict):
        license_id = license_info.get("spdx_id")
        if isinstance(license_id, str) and license_id:
            badges.append(_badge("License", license_id, "blue"))
    if repository.get("archived") is True:
        badges.append(_badge("Status", "Archived", "orange"))

    updated = _date_for(repository, pushed_first=True)
    updated_text = updated.isoformat() if updated is not None else "Unknown"
    return (
        '<td valign="top" width="50%">'
        f'<h3><a href="{url}">{html.escape(name)}</a></h3>'
        f"<p>{description}</p>"
        f"<p>{' '.join(badges)}</p>"
        f"{_html_topics(repository)}"
        f"<p><strong>Last updated:</strong> {updated_text}</p>"
        "</td>"
    )


def render_featured_repositories(
    repositories: Sequence[Repository],
    featured_names: Sequence[str] = FEATURED_REPOS,
) -> str:
    """Render cards in configured order, omitting repositories not in the API result."""
    by_name = {
        name.casefold(): repository
        for repository in repositories
        if (name := _string_value(repository, "name")) is not None
    }
    cards = [by_name[name.casefold()] for name in featured_names if name.casefold() in by_name]
    if not cards:
        return "No featured public repositories are currently available."

    rows = ["<table>", "<tbody>"]
    for index in range(0, len(cards), 2):
        rows.append("<tr>")
        rows.append(_featured_card(cards[index]))
        if index + 1 < len(cards):
            rows.append(_featured_card(cards[index + 1]))
        else:
            rows.append('<td width="50%"></td>')
        rows.append("</tr>")
    rows.extend(["</tbody>", "</table>"])
    return "\n".join(rows)


def _markdown_text(value: str) -> str:
    escaped = html.escape(value, quote=False)
    escaped = escaped.replace("|", "&#124;").replace("\r", " ").replace("\n", " ")
    for character in r"\`*_{}[]()#+-.!~":
        escaped = escaped.replace(character, f"\\{character}")
    return escaped


def _inline_code(value: str) -> str:
    escaped = html.escape(value.replace("\r", " ").replace("\n", " "), quote=False)
    return f"<code>{escaped.replace('|', '&#124;')}</code>"


def render_all_repositories(repositories: Sequence[Repository]) -> str:
    """Render all eligible repositories as a Markdown table."""
    ordered = sorted(
        repositories,
        key=lambda repository: (_string_value(repository, "name") or "").casefold(),
    )
    ordered.sort(
        key=lambda repository: (_format_date(repository.get("pushed_at")) or date.min,),
        reverse=True,
    )
    rows = [
        "| Repository | Description | Stack | Stats | Updated |",
        "| --- | --- | --- | --- | --- |",
    ]
    for repository in ordered:
        name = _string_value(repository, "name") or "Unknown repository"
        url = _safe_html_url(repository)
        description = _markdown_text(_description(repository))
        language = _string_value(repository, "language")
        stack = [_inline_code(language)] if language else []
        topics = repository.get("topics")
        if isinstance(topics, list):
            stack.extend(
                _inline_code(topic) for topic in topics[:3] if isinstance(topic, str) and topic
            )
        stack_text = ", ".join(stack) if stack else "—"
        stats = (
            f"★ {_number_value(repository, 'stargazers_count')} · "
            f"⑂ {_number_value(repository, 'forks_count')} · "
            f"Issues {_number_value(repository, 'open_issues_count')}"
        )
        pushed = _format_date(repository.get("pushed_at"))
        updated_text = pushed.isoformat() if pushed is not None else "—"
        rows.append(
            f"| [{_markdown_text(name)}](<{html.escape(url, quote=True)}>) "
            f"| {description} | {stack_text} | {stats} | {updated_text} |"
        )
    if not ordered:
        rows.append("| No public repositories found. | — | — | — | — |")
    return "\n".join(rows)


def render_repository_snapshot(repositories: Sequence[Repository]) -> str:
    """Render aggregate counts for the filtered public repository list."""
    stars = sum(_number_value(repository, "stargazers_count") for repository in repositories)
    forks = sum(_number_value(repository, "forks_count") for repository in repositories)
    languages = {
        language
        for repository in repositories
        if (language := _string_value(repository, "language")) is not None
    }
    recent_dates = [
        parsed
        for repository in repositories
        if (parsed := _date_for(repository, pushed_first=True)) is not None
    ]
    most_recent = max(recent_dates).isoformat() if recent_dates else "—"
    return "\n".join(
        [
            f"- **Public repositories:** {len(repositories)}",
            f"- **Stars:** {stars}",
            f"- **Forks:** {forks}",
            f"- **Languages:** {len(languages)}",
            f"- **Most recent update:** {most_recent}",
        ]
    )


def replace_marked_block(readme: str, start_marker: str, end_marker: str, content: str) -> str:
    """Replace exactly one marker-delimited section, failing closed on malformed markers."""
    if readme.count(start_marker) != 1 or readme.count(end_marker) != 1:
        raise ReadmeUpdateError(f"README must contain exactly one {start_marker} and {end_marker}.")
    start = readme.index(start_marker) + len(start_marker)
    end = readme.index(end_marker)
    if end < start:
        raise ReadmeUpdateError(f"README markers are out of order: {start_marker}, {end_marker}.")
    return f"{readme[:start]}\n\n{content.strip()}\n\n{readme[end:]}"


def replace_readme_blocks(readme: str, rendered: Mapping[str, str]) -> str:
    """Replace all three generated README blocks without appending on missing markers."""
    result = readme
    for section, (start_marker, end_marker) in MARKERS.items():
        if section not in rendered:
            raise ReadmeUpdateError(f"Missing generated content for the {section} README block.")
        result = replace_marked_block(result, start_marker, end_marker, rendered[section])
    return result.rstrip("\n") + "\n"


def render_blocks(repositories: Sequence[Repository]) -> dict[str, str]:
    """Render the featured, complete repository, and summary sections."""
    return {
        "featured": render_featured_repositories(repositories),
        "repos": render_all_repositories(repositories),
        "stats": render_repository_snapshot(repositories),
    }


def run_self_test() -> None:
    """Exercise filtering, escaping, and marker guards without making network calls."""
    fixtures: list[Repository] = [
        {
            "name": "portfolio-codewithbotina",
            "html_url": "https://github.com/CodeWithBotinaOficial/portfolio-codewithbotina",
            "description": "<script>alert('x')</script>",
            "private": False,
            "fork": False,
            "language": "Python",
            "topics": ["profile"],
            "stargazers_count": 2,
            "forks_count": 1,
            "open_issues_count": 0,
            "pushed_at": "2026-01-02T03:04:05Z",
            "updated_at": "2026-01-02T03:04:05Z",
            "license": {"spdx_id": "MIT"},
            "archived": False,
        },
        {
            "name": "forked-project",
            "html_url": "https://github.com/CodeWithBotinaOficial/forked-project",
            "private": False,
            "fork": True,
        },
        {
            "name": "CodeWithBotinaOficial",
            "html_url": "https://github.com/CodeWithBotinaOficial/CodeWithBotinaOficial",
            "private": False,
            "fork": False,
        },
    ]
    filtered = filter_repositories(fixtures)
    blocks = render_blocks(filtered)
    combined = "\n".join(blocks.values())
    assert [repo["name"] for repo in filtered] == ["portfolio-codewithbotina"]
    assert "forked-project" not in combined
    assert "CodeWithBotinaOficial/CodeWithBotinaOficial" not in combined
    assert "helloworld-subdomain" not in combined
    assert "portfolio-codewithbotina" in blocks["featured"]
    assert "codewithbotina-blog" not in blocks["featured"]
    assert "&lt;script&gt;" in blocks["featured"]
    assert "<script>" not in combined

    template = "\n".join(
        [
            MARKERS["featured"][0],
            MARKERS["featured"][1],
            MARKERS["repos"][0],
            MARKERS["repos"][1],
            MARKERS["stats"][0],
            MARKERS["stats"][1],
        ]
    )
    replaced = replace_readme_blocks(template, blocks)
    assert all(start in replaced and end in replaced for start, end in MARKERS.values())
    try:
        replace_marked_block("no markers", "<!-- START -->", "<!-- END -->", "content")
    except ReadmeUpdateError:
        pass
    else:
        raise AssertionError("Missing markers must fail replacement.")


def update_readme(token: str) -> int:
    """Fetch repositories and update the README in place; return the repo count."""
    session = create_session(token)
    repositories = fetch_repositories(session)
    try:
        readme = README_PATH.read_text(encoding="utf-8")
    except OSError as error:
        raise ReadmeUpdateError(f"Unable to read {README_PATH}: {error}") from error
    updated = replace_readme_blocks(readme, render_blocks(repositories))
    try:
        README_PATH.write_text(updated, encoding="utf-8", newline="\n")
    except OSError as error:
        raise ReadmeUpdateError(f"Unable to write {README_PATH}: {error}") from error
    return len(repositories)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run offline checks without calling GitHub",
    )
    args = parser.parse_args()

    if args.self_test:
        try:
            run_self_test()
        except AssertionError as error:
            print(f"README updater self-test failed: {error}", file=sys.stderr)
            return 1
        print("README updater self-test passed (offline).")
        return 0

    token = os.environ.get("GH_TOKEN", "").strip()
    if not token:
        print("GH_TOKEN is required to update the README.", file=sys.stderr)
        return 2
    try:
        repository_count = update_readme(token)
    except ReadmeUpdateError as error:
        print(f"README update failed: {error}", file=sys.stderr)
        return 1
    print(f"Public repositories: {repository_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
