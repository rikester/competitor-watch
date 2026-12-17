"""Snapshot fetcher, change detector, and email/webhook alert delivery."""

from __future__ import annotations

import hashlib
import json
import os
import smtplib
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

import requests
from dotenv import dotenv_values

from .diff_engine import PageDiff, compute_diff, html_to_lines, render_diff_markdown


@dataclass(frozen=True)
class WatchSettings:
    root: Path
    work_dir: Path
    output_dir: Path
    snapshots_dir: Path
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_pass: str
    sender_email: str

    @property
    def has_smtp(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_pass)


def load_settings(root: Path | None = None) -> WatchSettings:
    project_root = root or Path(__file__).resolve().parents[2]
    local_env = dotenv_values(project_root / ".env") if (project_root / ".env").is_file() else {}
    grant_env_path = project_root.parent / "grant-radar-bot" / ".env"
    grant_env = dotenv_values(grant_env_path) if grant_env_path.is_file() else {}

    def val(k: str, default: str = "") -> str:
        return (
            os.getenv(k)
            or local_env.get(k)
            or grant_env.get(k)
            or default
        ).strip()

    try:
        port = int(val("SMTP_PORT", "587"))
    except ValueError:
        port = 587

    work_dir = project_root / "work"
    output_dir = project_root / "output"
    snapshots_dir = work_dir / "snapshots"
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    return WatchSettings(
        root=project_root,
        work_dir=work_dir,
        output_dir=output_dir,
        snapshots_dir=snapshots_dir,
        smtp_host=val("SMTP_HOST"),
        smtp_port=port,
        smtp_user=val("SMTP_USER"),
        smtp_pass=val("SMTP_PASS"),
        sender_email=val("SENDER_EMAIL", "louis.gilson@gmail.com"),
    )


def _snapshot_path(snapshots_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return snapshots_dir / f"{digest}.json"


def scan_target(competitor: str, url: str, settings: WatchSettings) -> PageDiff | None:
    """Fetch a target URL, compare against prior snapshot, and return PageDiff if changed."""
    resp = requests.get(
        url,
        timeout=20,
        headers={"User-Agent": "CompetitorWatch/1.0 (+https://rikester.github.io/competitor-watch/)"},
    )
    resp.raise_for_status()
    new_lines = html_to_lines(resp.text)

    snap_file = _snapshot_path(settings.snapshots_dir, url)
    old_lines: list[str] = []
    has_prior = snap_file.is_file()
    if has_prior:
        old_lines = json.loads(snap_file.read_text(encoding="utf-8")).get("lines", [])

    snap_file.write_text(
        json.dumps(
            {
                "competitor": competitor,
                "url": url,
                "updated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "lines": new_lines,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    if not has_prior:
        return None

    diff = compute_diff(competitor, url, old_lines, new_lines)
    return diff if diff.has_changes else None


def run_client_scans(settings: WatchSettings) -> list[str]:
    """Scan all active clients in clients.json and deliver change alerts."""
    clients_path = settings.root / "clients.json"
    if not clients_path.is_file():
        return []

    raw = json.loads(clients_path.read_text(encoding="utf-8"))
    reports: list[str] = []
    for client in raw.get("clients", []):
        if not client.get("active", False):
            continue
        diffs: list[PageDiff] = []
        for t in client.get("targets", []):
            diff = scan_target(t.get("competitor", "Competitor"), t.get("url", ""), settings)
            if diff:
                diffs.append(diff)
        if not diffs:
            continue

        md_body = "\n\n".join(render_diff_markdown(d) for d in diffs)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M")
        out_file = settings.output_dir / f"alert_{stamp}.md"
        out_file.write_text(md_body, encoding="utf-8")
        reports.append(str(out_file))

        webhook = (client.get("webhook_url") or "").strip()
        if webhook:
            requests.post(webhook, json={"text": md_body[:1900], "content": md_body[:1900]}, timeout=15)

        to_email = (client.get("email") or "").strip()
        if to_email and "@" in to_email and settings.has_smtp:
            msg = EmailMessage()
            msg["Subject"] = f"[CompetitorWatch] {len(diffs)} competitor change(s) detected"
            msg["From"] = f"CompetitorWatch <{settings.sender_email}>"
            msg["To"] = to_email
            msg.set_content(md_body, charset="utf-8")
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as srv:
                srv.starttls()
                srv.login(settings.smtp_user, settings.smtp_pass)
                srv.send_message(msg)

    return reports
