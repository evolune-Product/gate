# Contributing

Issues and pull requests are welcome, especially new agent signatures: a bot login, co-author trailer or branch prefix that a coding agent uses and the gate does not yet recognise.

## Running the tests

```bash
pip install pytest cryptography pyyaml
pytest -q tests
```

The package has no runtime dependencies. Keep it that way: the Action runs on the runner's system Python with nothing installed.

## The engine

`evolune_gate/engine.py` is the same file the hosted Evolune service runs, so a verdict never depends on where it was computed. It must stay standard-library only. Changes to it are reviewed here and then carried into the hosted service unchanged.

Adding a vendor is one `AgentVendor(...)` entry in `VENDORS`, plus a test in `tests/test_engine.py` that shows a real pull request shape being identified.

## Releases

Each release gets an exact tag (`v1.2.3`) and moves the major tag (`v1`) to it, so workflows using `@v1` pick it up. Note the change in `CHANGELOG.md`.
