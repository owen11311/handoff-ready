# Security policy

## Reporting a vulnerability

Please report security issues privately through GitHub's private
vulnerability reporting for this repository ("Security" tab →
"Report a vulnerability"), instead of opening a public issue.

Please do not include real credentials, tokens, or personal data in a
report. If a handoff note you checked contained a real secret, rotate
that secret first — removing it from the note is not enough once it has
been shared.

## Scope

handoff-ready runs entirely locally: it reads the files you point it at,
makes no network requests, and never prints a matched secret back to the
terminal, logs, or JSON output.
