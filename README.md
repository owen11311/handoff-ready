# handoff-ready

A tiny, dependency-free checker for Markdown handoff notes — the notes one
person (or AI agent) leaves so the next one can resume the work without
re-reading the whole history.

A resumable handoff answers three questions:

1. **Done** — what is finished, and where the result lives
2. **Next** — the single next step, in execution order
3. **Pitfalls** — failed approaches, unreliable sources, known risks

`handoff-ready` verifies those sections exist and say something real, and
catches two common accidents: secrets pasted into a shared note, and local
file links that no longer point anywhere.

Chinese headings are supported too: `已完成` / `下一步` / `坑`, and
Japanese: `完了` / `次のステップ` / `注意点`.

## Install

```bash
pip install .
```

Or run it without installing, from a checkout:

```bash
PYTHONPATH=src python -m handoff_ready check HANDOFF.md
```

Requires Python 3.10+. No third-party dependencies.

## Usage

```bash
# Check a handoff (exit 0 = pass, 1 = problems, 2 = unreadable file)
handoff-ready check HANDOFF.md

# Machine-readable output for CI or agent pipelines
handoff-ready check --format json HANDOFF.md

# Treat warnings (broken local links, very long notes) as failures
handoff-ready check --strict HANDOFF.md

# Check every .md handoff under a directory, or read one from stdin
handoff-ready check docs/handoffs/
cat HANDOFF.md | handoff-ready check -

# Adjust the length warning (default 200 lines, 0 disables)
handoff-ready check --max-lines 120 HANDOFF.md

# Start a new handoff from the template
handoff-ready init HANDOFF.md
```

Example failure:

```text
HANDOFF.md: error [missing-section] missing required section 'pitfalls' (accepted headings: pitfalls, risks, gotchas, 坑, 风险, 注意事项)
HANDOFF.md:7: error [placeholder-section] section 'next' contains only placeholder text
```

## What it checks

| Check | Level | Meaning |
| --- | --- | --- |
| `missing-section` | error | Done / Next / Pitfalls heading absent |
| `empty-section` | error | Heading present but no content |
| `placeholder-section` | error | Content is only `TODO` / `待填` / etc. |
| `possible-secret` | error | API key, token, private key, or password assignment in the note (the secret itself is never printed) |
| `broken-local-link` | warning | Relative Markdown link target does not exist |
| `too-long` | warning | Note over 200 lines — the next reader pays for every line |
| `no-date` | warning | No date anywhere — the next reader cannot judge freshness |
| `done-no-evidence` | warning | Done claims completion without saying how it was verified |
| `next-no-condition` | warning | Next has no start/stop condition |

Freshness warnings separate "formally complete" from "safe to act on":
a note can have every section filled in and still be stale. They warn,
never fail; `--no-freshness` turns them off.

When a clue is found, the report shows the exact line it picked up
(`clue [date] ...`, `clue [done-evidence] ...`, `clue [next-condition] ...`)
so a human can judge whether it is real evidence or boilerplate — a
deadline is not a last-verified date, and "confirmed" without saying what
was looked at is not evidence. The machine shows its clues; the reader
makes the call.

## Why

Handoffs fail quietly. A note that says "mostly done, TODO" forces the next
person to redo the investigation, and a pasted API key in a shared folder is
a credential leak. This tool turns "write a good handoff" from a convention
into a check that runs in a second, locally or in CI.

## Development

```bash
python -m unittest discover -s tests -v
PYTHONPATH=src python -m handoff_ready check examples/good-handoff.md
```

## License

MIT. See [LICENSE](LICENSE).
