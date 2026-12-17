"""CLI entrypoint for CompetitorWatch."""

from __future__ import annotations

import argparse
from pathlib import Path

from .monitor import load_settings, run_client_scans


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="competitor-watch")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("scan", help="Scan active client targets in clients.json")
    sub.add_parser("build-site", help="Sync docs/index.html to site/index.html")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.cmd == "build-site":
        docs_index = settings.root / "docs" / "index.html"
        site_dir = settings.root / "site"
        site_dir.mkdir(parents=True, exist_ok=True)
        if docs_index.is_file():
            (site_dir / "index.html").write_text(docs_index.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Synced {docs_index} -> {site_dir / 'index.html'}")
        return 0

    reports = run_client_scans(settings)
    print(f"CompetitorWatch scan complete. Alert files generated: {len(reports)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
