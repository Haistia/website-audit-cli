# Contributing

Bug reports and focused pull requests are welcome.

- Python 3.10+, no runtime dependencies. Please keep it that way; the tool should run from a clone.
- Run the tests before opening a PR: `python -m unittest discover -s tests -t . -v`.
  New checks need a fixture case in `tests/sites.py` that fails without the check and passes with it.
- Lint: `ruff check .` (configuration in `pyproject.toml`).
- Commit messages follow Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`).
- A check should explain what it found in plain words and suggest the fix in its `detail` text.
