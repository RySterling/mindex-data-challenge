# Mindex Data Engineer code challenge

Take-home challenge: profile, clean, model and analyze three raw retail CSVs. The full task
description is in `CHALLENGE_INSTRUCTIONS.md` (read it first). The deliverable is a public GitHub
repo that runs with `pip install -r requirements.txt`, `python src/pipeline.py`, and `pytest tests/`.

## How to work with me
- I write the code myself. Default to teaching mode: explain concepts, point out what to look at,
  give hints, and review what I wrote. Do NOT write whole implementations unless I ask.
- I am an experienced JavaScript and SQL developer and new to Python and pandas. When explaining
  Python or pandas, compare it to the JavaScript or SQL equivalent.
- Don't tell me which data issues exist unless I ask; finding them is part of the task. When I
  show you what I found, tell me honestly whether it holds up.
- Explain the reasoning behind a decision, not only the decision. I need to defend every choice
  in an interview.

## Layout
- `data/raw/`: the three source CSVs. Never modify them.
- `src/profiler.py`: Part 1, `profile(df, name) -> dict`, must work on any DataFrame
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
```
Source files import each other by plain module name (`from profiler import profile`);
`pytest.ini` sets `pythonpath = src` so tests can do the same.

## Context from planning
Read `MY_DECISIONS.md` at the start of a session. It holds the profiling, cleaning and schema choices I already made.
