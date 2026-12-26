# Repository Rules

- Never add `Co-authored-by:` trailers or AI attribution trailers.
- Never use `git commit --no-verify`.
- Use Conventional Commits for every commit.
- Run `pre-commit run --all-files` before pushing.
- If an automated agent or tool proposes a commit with `Co-authored-by:`, reject it and rewrite the commit message.
- Keep GitHub Actions permissions minimal.
- Do not commit secrets.

## Metrics workflow exception

- The metrics workflow is the only workflow permitted to commit generated files under `metrics/`; commits must remain hook-enabled, and `git commit --no-verify` is prohibited.
- The bot commit must use the `github-actions[bot]` identity.
- The bot commit message must not contain `Co-authored-by:` or any AI attribution trailer.
- Any agent modifying `metrics/` by hand must not commit; only the workflow commits generated metrics.
