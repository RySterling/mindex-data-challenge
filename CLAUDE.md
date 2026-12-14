# Mindex Data Engineer code challenge

Take-home challenge: profile, clean, model and analyze three raw retail CSVs. The full task
description is in `CHALLENGE_INSTRUCTIONS.md` (read it first). The deliverable is a public GitHub
repo that runs with `pip install -r requirements.txt`, `python src/pipeline.py`, and `pytest tests/`.

## How to work with me
- Plan changed: the code is AI-written, built one milestone at a time. After each milestone I review
  it, write my own notes, and commit with my own message. Stop after each milestone; never run git.
- Milestones: 1) date + region helpers and profiler, 2) cleaner, 3) schema + loader, 4) analytics,
  5) pipeline, 6) remaining tests, 7) README written from my notes.
- The decisions are mine (see `MY_DECISIONS.md`). Code must follow them; if code and decisions
  disagree, point it out instead of silently changing either.
- I am an experienced JavaScript and SQL developer and new to Python and pandas. When explaining
  Python or pandas, compare it to the JavaScript or SQL equivalent.
- Explain the reasoning behind a decision, not only the decision. I need to defend every choice
  in an interview, so quiz me when I ask.
- Code standards: vectorized pandas (no row loops where a column operation works), type hints,
  short docstrings, `ruff check` and `ruff format` clean (config in `pyproject.toml`).

## Layout
- `data/raw/`: the three source CSVs. Never modify them.
- `src/dates.py`: shared date helpers (separator decides the format: slash = month first, dash = day first)
- `src/regions.py`: US state -> Census region lookup
- `src/profiler.py`: Part 1, `profile(df, name, as_of) -> dict`, must work on any DataFrame
- `src/cleaner.py`: Part 2, one small function per issue
- `src/schema.sql` and `src/loader.py`: Part 3, star schema in SQLite (`output/warehouse.db`)
- `src/analytics.py`: Part 4, the five business questions
- `src/pipeline.py`: runs everything in order
- `tests/`: Part 5, pytest tests
- `README.md`: Part 6, my own documentation (replace the template)
- `output/`: generated files; not committed (see `.gitignore`)

## Commands (Windows PowerShell)
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/pipeline.py
pytest tests/
ruff check src tests     # lint (pip install ruff)
```
Source files import each other by plain module name (`from profiler import profile`);
`pytest.ini` sets `pythonpath = src` so tests can do the same.

## Context from planning
Read `MY_DECISIONS.md` at the start of a session. It holds the profiling, cleaning and schema choices I already made.
