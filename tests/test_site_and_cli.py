#!/usr/bin/env python3
"""Validation suite for StackAudit HTML output, JSON-LD, CLI, and humanizer rules."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

BANNED_PATTERNS = [
    r"\u2014",  # em dash
    r"\u2013",  # en dash
    r"[\u201c\u201d]",  # curly double quotes
    r"\bdelve(?:s|d)?\b",
    r"\btapestry\b",
    r"\bgame[- ]changer\b",
    r"\bpivotal\b",
    r"\btestament\b",
    r"\bunderscore(?:s|d)?\b",
    r"\bseamless(?:ly)?\b",
    r"\bempower(?:s|ed|ing)?\b",
    r"\bshowcase(?:s|d|ing)?\b",
    r"\benhance(?:s|d|ing)?\b",
    r"\badditionally\b",
    r"\bvaluable\b",
    r"\bvibrant\b",
    r"\brather than\b",
    r"\bnot (?:just|only|merely)\b",
    r"\bboasts\b",
    r"\bserves as\b",
    r"Looking for .+\?",
]


class StackAuditValidationTests(unittest.TestCase):
    def test_html_pages_jsonld_gsc_and_links(self) -> None:
        html_files = sorted(DOCS.rglob("*.html"))
        self.assertGreaterEqual(len(html_files), 126)

        for hf in html_files:
            text = hf.read_text(encoding="utf-8")
            self.assertIn(
                'name="google-site-verification" content="HqgfQrEQATXaycciOAu8GzuJP8BSRHtaR1JrgBtnApU"',
                text,
                f"Missing GSC meta tag in {hf}",
            )
            blocks = re.findall(
                r'<script type="application/ld\+json">(.*?)</script>', text, re.S
            )
            self.assertGreaterEqual(len(blocks), 2, f"Expected JSON-LD schemas in {hf}")
            for b in blocks:
                parsed = json.loads(b)
                self.assertIn("@type", parsed)

            # Check relative internal links exist on disk
            for href in re.findall(r'href="([^"#?]+)"', text):
                if href.startswith(("http://", "https://", "mailto:")):
                    continue
                target = (hf.parent / href).resolve()
                self.assertTrue(target.exists(), f"Broken relative link {href} in {hf}")

    def test_sitemap_matches_html_files(self) -> None:
        tree = ET.parse(DOCS / "sitemap.xml")
        urls = [elem.text for elem in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        html_files = list(DOCS.rglob("*.html"))
        self.assertEqual(len(urls), len(html_files))
        self.assertTrue((DOCS / ".nojekyll").exists())
        self.assertTrue((DOCS / "robots.txt").exists())
        self.assertTrue((DOCS / "llms.txt").exists())
        self.assertTrue((ROOT / "llms.txt").exists())

    def test_cli_audit_stack_runs(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "audit_stack.py"),
                "--apps",
                "helpdesk",
                "loop-returns",
                "--orders",
                "1500",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["orders_per_month"], 1500)
        self.assertGreater(out["current_monthly_usd"], 0)

    def test_humanizer_cleanliness(self) -> None:
        targets = [ROOT / "README.md", ROOT / "llms.txt"] + sorted(DOCS.rglob("*.html"))
        for path in targets:
            content = path.read_text(encoding="utf-8")
            # Strip inline script tags so we inspect visible HTML/prose and metadata
            prose = re.sub(r"<script\b[^>]*>.*?</script>", "", content, flags=re.S)
            for pat in BANNED_PATTERNS:
                m = re.search(pat, prose, flags=re.IGNORECASE)
                self.assertIsNone(
                    m,
                    f"Banned AI tell '{pat}' matched '{m.group(0) if m else ''}' in {path}",
                )


if __name__ == "__main__":
    unittest.main()
