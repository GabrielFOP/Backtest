# backtest

Foxbit raw-trade ETL and backtesting toolkit.

The pipeline extracts raw trades from the Foxbit REST API, transforms them into
a columnar shape, and stores them in a local DuckDB database.

## Requirements

- [uv](https://docs.astral.sh/uv/) (manages Python and all dependencies)

If you don't have uv yet:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Setup (one line)

```bash
uv sync
```

That's it. This single command:

- downloads **Python 3.14** (pinned in `.python-version`) if it isn't present,
- creates the `.venv` virtual environment,
- installs the runtime **and** dev dependencies from the locked `uv.lock`.

No manual `venv`, no `pip install`, no activation needed — prefix commands with
`uv run` and uv uses `.venv` automatically.

## Run the app

The easiest way is the helper script:

```bash
./run.sh                    # defaults
./run.sh ethbrl             # custom symbol
./run.sh btcbrl 2026-02-01 2026-02-02 # symbol + date range
./run.sh --help             # script usage
./run.sh -- --help          # pass --help to main.py
```

`run.sh` auto-detects `uv` and sets `PYTHONPATH` correctly. You can also run
through `uv` directly:

```bash
uv run python src/main.py                              # defaults
uv run python src/main.py ethbrl                       # custom symbol
uv run python src/main.py btcbrl 2026-02-01 2026-02-02 # symbol + date range
uv run python src/main.py --help                       # usage
```

### Helper script options

```bash
./run.sh --check      # ruff + mypy + pytest
./run.sh --lint       # ruff check only
./run.sh --format     # ruff format only
./run.sh --typecheck  # mypy only
./run.sh --test       # pytest only
./run.sh --clean      # remove logs/ and database/
./run.sh --env        # show environment variables
./run.sh --install    # uv sync
```

## Checks (lint, types, tests + coverage)

Run everything the CI gate runs, in one command:

```bash
uv run tox
```

This runs, in order:

| Environment      | Command                                   | What it checks                          |
| ---------------- | ----------------------------------------- | --------------------------------------- |
| `lint`           | `ruff check` + `ruff format --check`      | style, imports, common bug patterns     |
| `type`           | `mypy`                                     | static types                            |
| `py314` / `tests`| `pytest` (with coverage)                  | test suite + line/branch coverage       |

Run a single check:

```bash
uv run tox -e lint          # linting only
uv run tox -e lint -- --fix # ...and auto-fix what ruff can
uv run tox -e type          # type checking only
uv run tox -e tests         # tests + coverage only
```

Or invoke the tools directly (faster inner loop):

```bash
uv run pytest               # tests + coverage
uv run ruff check .         # lint
uv run ruff format .        # auto-format
uv run mypy                 # type check
```

`tox` is fail-fast: it exits non-zero if any environment fails — a bad format,
lint error, type error, or failing test all break the run, and `pytest -x`
stops at the first failing test.

## Test layout

```
tests/
├── unit/          # fast, isolated tests — mirrors the src/ package structure
│   ├── tools/…    #   e.g. tools/rate_limiter/test_token_bucket.py
│   ├── utils/…
│   └── handlers/… #   per-service tests (transform, save)
├── parity/        # DuckDB schema matches the DTO mapping (foxbit_trades)
└── integration/   # handlers end-to-end (extract→transform→save), HTTP stubbed
```

Run a single group:

```bash
uv run pytest tests/unit
uv run pytest tests/parity
uv run pytest tests/integration
```

## Adding dependencies

```bash
uv add <package>            # runtime dependency
uv add --dev <package>      # dev/tooling dependency
```

Both update `pyproject.toml` and `uv.lock`; commit the lockfile.
