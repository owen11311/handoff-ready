# Changelog

## 0.3.0

- Freshness warnings (never failures): `no-date` when the note carries no
  date, `done-no-evidence` when Done claims completion without saying how
  it was verified, `next-no-condition` when Next has no start/stop
  condition. Suggested by a reader: separate "formally complete" from
  "safe to act on". `--no-freshness` disables them.
- Template now includes a `Last verified: <YYYY-MM-DD>` line.

## 0.2.0

- Fix: the generated template no longer passes its own check — unfilled
  `<...>` placeholder text is now detected.
- Headings and links inside fenced code blocks no longer count as real
  sections or broken links (secrets are still flagged everywhere).
- Japanese headings are supported: `完了` / `次のステップ` / `注意点`.
- More secret shapes detected: Slack tokens, Google API keys, JWTs,
  bearer tokens, and generic `api_key = ...` assignments.
- `check` accepts directories (searched recursively for `.md` files)
  and `-` to read a handoff from stdin.
- New `--max-lines` option (default 200, `0` disables the length warning).

## 0.1.0

- Initial release: Done / Next / Pitfalls section checks (English and
  Chinese headings), placeholder detection, secret-pattern detection without
  echoing secrets, broken local link warnings, text and JSON output,
  `--strict` mode, and a handoff template generator.
