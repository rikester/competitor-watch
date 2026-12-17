import unittest

from competitor_watch.diff_engine import compute_diff, extract_prices, html_to_lines, render_diff_markdown


class TestDiffEngine(unittest.TestCase):
    def test_html_to_lines_strips_scripts_and_tags(self) -> None:
        raw = "<html><head><script>bad()</script></head><body><h1>Pricing</h1><p>Pro Plan $49/mo</p></body></html>"
        self.assertEqual(html_to_lines(raw), ["Pricing", "Pro Plan $49/mo"])

    def test_detects_price_and_tier_changes(self) -> None:
        old_lines = ["Starter", "$49/mo", "Up to 5 seats"]
        new_lines = ["Starter", "$79/mo", "Up to 10 seats"]
        diff = compute_diff("Acme", "https://acme.test/pricing", old_lines, new_lines)
        self.assertTrue(diff.has_changes)
        self.assertTrue(diff.price_changed)
        self.assertEqual(diff.old_prices, ["$49/mo"])
        self.assertEqual(diff.new_prices, ["$79/mo"])
        md = render_diff_markdown(diff)
        self.assertIn("Previous prices: $49/mo -> New prices: $79/mo", md)

    def test_no_change_returns_empty_diff(self) -> None:
        lines = ["Pro", "$99/mo"]
        diff = compute_diff("Acme", "https://acme.test/pricing", lines, lines)
        self.assertFalse(diff.has_changes)
        self.assertFalse(diff.price_changed)

    def test_extract_prices_deduplicates(self) -> None:
        self.assertEqual(extract_prices(["$49/mo", "Save with $49/mo or $149/yr"]), ["$49/mo", "$149/yr"])


if __name__ == "__main__":
    unittest.main()
