from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.markdown_parser import (
    convert_html_to_markdown,
    detect_html_corruption,
    extract_article_html,
    is_suspicious_shrinkage,
    validate_extracted_markdown,
    validate_notebook_bytes,
    validate_raw_markdown_bytes,
)


COMPLEX_DEVSITE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Prompt Optimization Guide | Google Cloud</title></head>
<body>
  <header>Global Top Navigation Noise</header>
  <nav class="devsite-breadcrumb-list">Home &gt; Docs &gt; Prompts</nav>
  <article>
    <div class="devsite-banner">Announcement banner noise</div>
    <div class="devsite-article-body">
      <a href="/docs/page.md">View Markdown</a>
      <h1>Prompt Optimization Guide</h1>
      <p>Section titled “Prompt Optimization Guide”</p>
      <h2></h2>
      <div class="nested-wrapper">
        <div class="deep-inner">
          <p>Use <strong>structured</strong>, <em>concise</em>, and <del>ambiguous</del> instructions with <code>XML</code> tags.</p>
        </div>
      </div>

      <aside class="note">
        <p><strong>Note:</strong> Keep system instructions modular and testable.</p>
      </aside>

      <aside class="warning">
        <p>Warning: Avoid hardcoding secrets inside prompts.</p>
      </aside>

      <aside class="toc" aria-label="On this page">
        <ul><li>Should be ignored TOC item</li></ul>
      </aside>

      <ol start="3">
        <li>
          <p>First numbered step without detached bullet newline.</p>
          <p>Second paragraph inside step 3.</p>
          <ul>
            <li>Nested bullet item A</li>
            <li>Nested bullet item B with <code>inline `backtick` code</code></li>
          </ul>
        </li>
        <li>Fourth numbered step.</li>
      </ol>

      <devsite-code language="py">
        <pre><span class="line-number">1</span>def optimize(prompt: str) -&gt; str:
    return f"&lt;task&gt;{prompt}&lt;/task&gt;"</pre>
      </devsite-code>

      <table>
        <thead>
          <tr>
            <th align="left">Parameter</th>
            <th style="text-align: center">Syntax</th>
            <th align="right">Default</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Union Type</td>
            <td><code>str | None</code></td>
            <td>1.0</td>
          </tr>
        </tbody>
      </table>

      <button>Send feedback</button>
    </div>
    <devsite-page-rating>Was this helpful?</devsite-page-rating>
  </article>
  <footer>Copyright Footer Noise</footer>
</body>
</html>
"""


class TestMarkdownParserAndGuards(unittest.TestCase):
    def test_nested_div_depth_extraction_does_not_truncate(self) -> None:
        extracted = extract_article_html(COMPLEX_DEVSITE_HTML)
        self.assertIn("Prompt Optimization Guide", extracted)
        self.assertIn("Union Type", extracted)  # Appears AFTER nested </div></div>!
        self.assertNotIn("Global Top Navigation Noise", extracted)
        self.assertNotIn("Was this helpful?", extracted)

    def test_complex_devsite_html_to_markdown_fidelity(self) -> None:
        md = convert_html_to_markdown(COMPLEX_DEVSITE_HTML, base_url="https://docs.cloud.google.com/docs/page")

        # Noise stripped
        self.assertNotIn("Global Top Navigation Noise", md)
        self.assertNotIn("Announcement banner noise", md)
        self.assertNotIn("Should be ignored TOC item", md)
        self.assertNotIn("View Markdown", md)
        self.assertNotIn("Send feedback", md)
        self.assertNotIn("Section titled", md)
        # Empty <h2></h2> suppressed
        self.assertNotRegex(md, r"(?m)^##\s*$")

        # Rich inline formatting
        self.assertIn("**structured**, *concise*, and ~~ambiguous~~ instructions with `XML` tags.", md)

        # Callouts preserved & formatted as GFM alerts
        self.assertIn("> [!NOTE]\n> Keep system instructions modular and testable.", md)
        self.assertIn("> [!WARNING]\n> Avoid hardcoding secrets inside prompts.", md)

        # Nested ordered & unordered lists with start=3 and no detached bullet breaks
        self.assertIn("3. First numbered step without detached bullet newline.", md)
        self.assertIn("  - Nested bullet item A", md)
        self.assertIn("  - Nested bullet item B with ``inline `backtick` code``", md)
        self.assertIn("4. Fourth numbered step.", md)

        # Code block language normalized (`py` -> `python`) and line-number span stripped
        self.assertIn("```python\ndef optimize(prompt: str) -> str:\n    return f\"<task>{prompt}</task>\"\n```", md)

        # Table alignment + pipe inside inline code escaped exactly once (`str \| None`)
        self.assertIn("| Parameter | Syntax | Default |", md)
        self.assertIn("| :--- | :---: | ---: |", md)
        self.assertIn("| Union Type | `str \\| None` | 1.0 |", md)

    def test_notebook_validation_guard(self) -> None:
        valid_nb = json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["# Prompting"]}],
            }
        ).encode("utf-8")
        ok, reason = validate_notebook_bytes(valid_nb)
        self.assertTrue(ok, reason)

        for bad_payload in (
            b"not json at all" * 10,
            b'{"error": "rate limit exceeded", "code": 429}' + b" " * 60,
            b'{"nbformat": 4, "cells": []}' + b" " * 60,
            b'{"nbformat": 4, "cells": [{"bad": 1}]}' + b" " * 60,
        ):
            ok, _ = validate_notebook_bytes(bad_payload)
            self.assertFalse(ok)

    def test_soft_404_auth_wall_and_spa_shell_guards(self) -> None:
        # Raw markdown guard rejects HTML disguised as .md.txt
        ok, reason = validate_raw_markdown_bytes(b"<!DOCTYPE html><html><body>Page</body></html>" * 5, "text/plain")
        self.assertFalse(ok)
        self.assertIn("html", reason)

        ok, reason = validate_raw_markdown_bytes(b"# 404 Page Not Found\nSorry, the requested URL was not found on this server." * 2)
        self.assertFalse(ok)
        self.assertIn("soft_404", reason)

        # Auth wall redirect detection
        ok, reason = detect_html_corruption("<html><title>Sign in</title></html>", "https://accounts.google.com/ServiceLogin?continue=x")
        self.assertFalse(ok)
        self.assertIn("auth_wall", reason)

        # HTTP-200 Soft-404 HTML title detection
        ok, reason = detect_html_corruption("<html><head><title>Sorry, this page can't be found. - Help</title></head></html>", "https://support.google.com/x")
        self.assertFalse(ok)
        self.assertIn("soft_404", reason)

        # Empty SPA shell detection
        spa_md = convert_html_to_markdown("<html><body><div id='root'></div></body></html>")
        ok, reason = validate_extracted_markdown(spa_md)
        self.assertFalse(ok)

    def test_shrinkage_guard_thresholds(self) -> None:
        # 5000B dropping to 1000B in same mode -> suspicious shrinkage!
        self.assertTrue(is_suspicious_shrinkage(5000, 1000, same_source_mode=True))
        # Normal minor edit 5000B -> 4200B -> allowed
        self.assertFalse(is_suspicious_shrinkage(5000, 4200, same_source_mode=True))
        # Mode migration (HTML -> official raw Markdown) -> allowed
        self.assertFalse(is_suspicious_shrinkage(5000, 1800, same_source_mode=False))
        # Small file 400B -> 150B -> ignored
        self.assertFalse(is_suspicious_shrinkage(400, 150, same_source_mode=True))


if __name__ == "__main__":
    unittest.main()
