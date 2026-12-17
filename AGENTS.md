# CompetitorWatch — Project Harness

## Purpose & Stack
- Automated competitor pricing & landing-page diff monitor (`$49/mo` Starter, `$149/mo` Agency).
- Python `>=3.12,<3.14` managed with `uv`, stdlib `html.parser` + `difflib`, `requests`, `python-dotenv`, and `harness2`.

## Key Commands (PowerShell)
- Sync environment: `uv sync`
- Run unit tests: `uv run python -m unittest discover -s tests`
- Run live scan: `uv run competitor-watch scan`
- Rebuild storefront: `uv run competitor-watch build-site`

## Workspace Layout
- `src/competitor_watch/` — `diff_engine.py`, `monitor.py`, `cli.py`
- `tests/` — unit tests for HTML extraction, price-diff detection, and alert formatting
- `docs/` & `site/` — static GitHub Pages storefront (`index.html`)
- `clients.json` (gitignored) — active paying/trial clients & their watched URLs

## Guardrails
- Never commit `.env`, `clients.json`, `work/`, or `output/`.
- Always test HTML/diff changes with `uv run python -m unittest discover -s tests`.
