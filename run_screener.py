#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener -- One-Click Entry
Runs the full screening pipeline and generates the HTML report.

Usage:
  python run_screener.py                               # Default config
  python run_screener.py /path/to/config.json          # Custom config
"""

import sys
from pathlib import Path

# Ensure scripts directory is importable
sys.path.insert(0, str(Path(__file__).parent))

from scripts.screener_engine import main as run_engine
from scripts.generate_report import load_results, generate_html


def main():
    # Step 1: Run screening engine
    print("=" * 100)
    print("  Step 1/2: Running Screening Engine")
    print("=" * 100)
    results = run_engine()

    # Step 2: Generate HTML report
    print("\n" + "=" * 100)
    print("  Step 2/2: Generating HTML Report")
    print("=" * 100)

    if results is None:
        # Try loading from file
        results = load_results()

    if results:
        html = generate_html(results)
        out_dir = Path(__file__).parent / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "report.html"
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f"\n  [OK] Report saved: {out_path}")
        print(f"  Open in browser to view.")
    else:
        print("  [WARN] Could not generate report: no results data.")

    print("\n" + "=" * 100)
    print("  All done!")
    print("=" * 100)


if __name__ == "__main__":
    main()
