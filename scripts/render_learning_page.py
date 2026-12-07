"""Render docs/learning-pathway.md as the site's learn.html page.

The Markdown is the source of truth. This script only wraps the rendered body
in the site chrome and adds MathJax, so the repository document and the public
page cannot drift apart.

Usage:
    python scripts/render_learning_page.py --out ../auction-war-room-pages/learn.html
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "learning-pathway.md"

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>How this was built: the mathematics of an IPL auction model</title>
  <meta name="description" content="The mathematics, statistics, probability and machine learning behind Auction War Room, written as a textbook for readers with no machine-learning or Python background.">
  <link rel="stylesheet" href="style.css">
  <script>
    window.MathJax = {
      tex: {
        inlineMath: [['\\\\(', '\\\\)']],
        displayMath: [['\\\\[', '\\\\]']]
      },
      svg: { fontCache: 'global' }
    };
  </script>
  <script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
</head>
<body>
  <a class="skip" href="#content">Skip to content</a>
  <header class="masthead">
    <div class="masthead-inner">
      <a class="wordmark" href="./">Auction War Room</a>
      <nav aria-label="Site">
        <a href="./">The project</a>
        <a href="results.html">Results</a>
        <a href="learn.html" aria-current="page">How it was built</a>
        <a href="https://github.com/KshitijV97/auction-war-room">Code</a>
      </nav>
    </div>
  </header>

  <section class="board board--short" aria-labelledby="learn-title">
    <div class="board-inner">
      <h1 id="learn-title">How this was built</h1>
      <p class="lede">The mathematics of an IPL auction model, from the first rule to the last backtest. No machine-learning or Python background assumed.</p>
    </div>
  </section>

  <main id="content">
    <div class="column textbook">
__BODY__
    </div>
  </main>
</body>
</html>
"""


def render_body() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    # The site hero carries the title and subtitle; drop the Markdown copies.
    text = re.sub(r"\A# .*?\n\n## .*?\n\n", "", text, count=1)
    result = subprocess.run(
        [
            "pandoc",
            "-f",
            "markdown+tex_math_dollars",
            "-t",
            "html5",
            "--mathjax",
        ],
        input=text,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or "pandoc failed")
    body = result.stdout
    # Pandoc keeps the period in "Part I. The room"; GitHub drops it. Make the
    # in-page contents links work on both by using GitHub's slug form.
    body = re.sub(
        r'id="([^"]*)"', lambda m: 'id="' + m.group(1).replace(".", "") + '"', body
    )
    body = re.sub(
        r'href="#([^"]*)"',
        lambda m: 'href="#' + m.group(1).replace(".", "") + '"',
        body,
    )
    return body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="path to write learn.html")
    args = parser.parse_args()

    body = render_body()
    html = TEMPLATE.replace("__BODY__", body)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(html):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
