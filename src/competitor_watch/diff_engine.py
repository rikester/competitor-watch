"""HTML-to-text extractor, pricing detector, and line-level diff engine."""

from __future__ import annotations

import difflib
import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser

_PRICE_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d{2})?(?:\s*/\s*(?:mo|month|yr|year|user|seat))?",
    re.IGNORECASE,
)
_SPACE_RE = re.compile(r"[ \t\r\f\v]+")


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "head"}
    _BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "section", "article", "br", "hr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in self._SKIP:
            self._skip_depth += 1
            return
        if self._skip_depth == 0 and low in self._BLOCK:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in self._SKIP:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth == 0 and low in self._BLOCK:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._parts.append(data)

    def get_lines(self) -> list[str]:
        raw = html.unescape("".join(self._parts)).replace("\xa0", " ")
        lines = [_SPACE_RE.sub(" ", line).strip() for line in raw.splitlines()]
        return [line for line in lines if line]


def html_to_lines(raw_html: str) -> list[str]:
    """Extract clean, normalized non-empty text lines from raw HTML."""
    parser = _TextExtractor()
    parser.feed(raw_html)
    parser.close()
    return parser.get_lines()


def extract_prices(lines: list[str]) -> list[str]:
    """Return unique price tokens (e.g. '$49/mo', '$149') preserving order."""
    seen: set[str] = set()
    found: list[str] = []
    for line in lines:
        for match in _PRICE_RE.findall(line):
            norm = _SPACE_RE.sub(" ", match).strip()
            if norm not in seen:
                seen.add(norm)
                found.append(norm)
    return found


@dataclass(frozen=True)
class PageDiff:
    competitor: str
    url: str
    added_lines: list[str]
    removed_lines: list[str]
    old_prices: list[str]
    new_prices: list[str]

    @property
    def has_changes(self) -> bool:
        return bool(self.added_lines or self.removed_lines)

    @property
    def price_changed(self) -> bool:
        return self.old_prices != self.new_prices


def compute_diff(
    competitor: str,
    url: str,
    old_lines: list[str],
    new_lines: list[str],
) -> PageDiff:
    """Compute added/removed lines and pricing changes between two page snapshots."""
    added: list[str] = []
    removed: list[str] = []

    for line in difflib.ndiff(old_lines, new_lines):
        if line.startswith("+ "):
            text = line[2:].strip()
            if text:
                added.append(text)
        elif line.startswith("- "):
            text = line[2:].strip()
            if text:
                removed.append(text)

    return PageDiff(
        competitor=competitor,
        url=url,
        added_lines=added,
        removed_lines=removed,
        old_prices=extract_prices(old_lines),
        new_prices=extract_prices(new_lines),
    )


def render_diff_markdown(diff: PageDiff) -> str:
    """Render a concise Markdown alert summary for a detected competitor change."""
    lines = [
        f"### {diff.competitor} — Change Detected",
        f"- **URL:** {diff.url}",
        f"- **Pricing Changed:** {'YES' if diff.price_changed else 'No'}",
    ]
    if diff.price_changed:
        lines.append(
            f"  - Previous prices: {', '.join(diff.old_prices) or 'None'} -> New prices: {', '.join(diff.new_prices) or 'None'}"
        )
    if diff.removed_lines:
        lines.append("- **Removed:**")
        for item in diff.removed_lines[:10]:
            lines.append(f"  - ~~{item}~~")
    if diff.added_lines:
        lines.append("- **Added:**")
        for item in diff.added_lines[:10]:
            lines.append(f"  - {item}")
    return "\n".join(lines)
