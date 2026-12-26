"""Tests for dynamic README repository rendering."""

import pytest
from update_readme import (
    FEATURED_REPOS,
    MARKERS,
    ReadmeUpdateError,
    filter_repositories,
    render_all_repositories,
    render_featured_repositories,
    replace_marked_block,
    replace_readme_blocks,
)


@pytest.fixture
def repositories() -> list[dict[str, object]]:
    return [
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
        {
            "name": "private-project",
            "html_url": "https://github.com/CodeWithBotinaOficial/private-project",
            "private": True,
            "fork": False,
        },
    ]


def test_forks_and_excluded_repositories_are_filtered(
    repositories: list[dict[str, object]],
) -> None:
    filtered = filter_repositories(repositories)

    assert [repository["name"] for repository in filtered] == ["portfolio-codewithbotina"]


def test_missing_featured_repositories_are_skipped(
    repositories: list[dict[str, object]],
) -> None:
    featured = render_featured_repositories(filter_repositories(repositories))

    assert "portfolio-codewithbotina" in featured
    assert "codewithbotina-blog" not in featured
    assert "minecraft-bedrock-server" not in featured


def test_api_description_is_escaped_for_html_and_markdown(
    repositories: list[dict[str, object]],
) -> None:
    repositories[0]["description"] = (
        "<script>alert('x')</script> [click](https://example.com)"
    )
    filtered = filter_repositories(repositories)
    featured = render_featured_repositories(filtered)
    all_repositories = render_all_repositories(filtered)

    assert "&lt;script&gt;" in featured
    assert "<script>" not in featured
    assert "&lt;script&gt;" in all_repositories
    assert "<script>" not in all_repositories
    assert r"\[click\]\(https://example\.com\)" in all_repositories


def test_stack_values_are_escaped_as_inline_code(
    repositories: list[dict[str, object]],
) -> None:
    repositories[0]["language"] = "C# <script>"
    repositories[0]["topics"] = ["safe|topic"]

    rendered = render_all_repositories(filter_repositories(repositories))

    assert "<code>C# &lt;script&gt;</code>" in rendered
    assert "<code>safe&#124;topic</code>" in rendered


def test_marker_replacement_succeeds_for_all_readme_blocks() -> None:
    template = "\n".join(marker for start, end in MARKERS.values() for marker in (start, end))
    rendered = {"featured": "cards", "repos": "repository table", "stats": "summary"}

    result = replace_readme_blocks(template, rendered)

    assert "cards" in result
    assert "repository table" in result
    assert "summary" in result
    assert result.endswith("\n")
    assert not result.endswith("\n\n")


def test_marker_replacement_fails_when_marker_is_missing() -> None:
    with pytest.raises(ReadmeUpdateError, match="exactly one"):
        replace_marked_block("<!-- START -->", "<!-- START -->", "<!-- END -->", "content")


def test_deleted_repositories_are_absent_from_rendered_output(
    repositories: list[dict[str, object]],
) -> None:
    filtered = filter_repositories(repositories)
    rendered = "\n".join(
        [
            render_featured_repositories(filtered),
            render_all_repositories(filtered),
        ]
    )

    assert "helloworld-subdomain" not in rendered


def test_all_repositories_sort_by_push_date_then_name() -> None:
    repositories = [
        {
            "name": name,
            "html_url": f"https://github.com/CodeWithBotinaOficial/{name}",
            "private": False,
            "fork": False,
            "pushed_at": pushed_at,
        }
        for name, pushed_at in [
            ("zeta", "2026-01-01T00:00:00Z"),
            ("newest", "2026-02-01T00:00:00Z"),
            ("alpha", "2026-01-01T00:00:00Z"),
        ]
    ]

    rendered = render_all_repositories(filter_repositories(repositories))

    assert rendered.index("[newest]") < rendered.index("[alpha]")
    assert rendered.index("[alpha]") < rendered.index("[zeta]")


def test_featured_repository_order_matches_configuration(
    repositories: list[dict[str, object]],
) -> None:
    filtered = filter_repositories(repositories)
    featured_names = ["missing-first", "portfolio-codewithbotina"]
    featured = render_featured_repositories(filtered, featured_names)

    assert FEATURED_REPOS[0] == "codewithbotina-blog"
    assert featured.index("portfolio-codewithbotina") < featured.index("</table>")
