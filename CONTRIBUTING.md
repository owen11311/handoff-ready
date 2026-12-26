# Contributing

Issues and pull requests are welcome.

- Keep the tool dependency-free (Python standard library only).
- Every new check needs a test in `tests/test_core.py`.
- Never print a matched secret in output, logs, or test fixtures.
- Run before submitting:

```bash
python -m unittest discover -s tests -v
PYTHONPATH=src python -m handoff_ready check examples/good-handoff.md
```
