#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener -- WeChat Work (WeCom) Push
Sends screening results to a WeChat Work group bot via Markdown webhook.

Usage:
  python send_wecom.py                    # Push latest results
  python send_wecom.py --test             # Send test message
"""

import json
import os
import sys
import urllib.request
from pathlib import Path


def load_config():
    """Load config and return webhook URL."""
    for candidate in [
        Path(__file__).parent.parent / "a-stock-screener-config.json",
        Path.cwd() / "a-stock-screener-config.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
                adapter = cfg.get('adapters', {}).get('wechatwork', {})
                if adapter.get('enabled'):
                    return adapter.get('webhook_url', '')
    return os.environ.get('WECOM_WEBHOOK_URL', '')


def load_results():
    """Load latest screening results."""
    for candidate in [
        Path(__file__).parent.parent / "output" / "screener_results.json",
        Path.cwd() / "output" / "screener_results.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)
    return None


def format_markdown(results):
    """Format results as WeCom Markdown message."""
    r = results
    lines = [
        f"# A-Stock Screener | {r.get('run_date', '-')}",
        f"**{r.get('total_scanned', 0):,}** scanned -> **{r.get('after_hard_filter', 0)}** passed -> **{len(r.get('portfolio', []))}** selected",
        "",
        "## Recommended Portfolio",
    ]

    for p in r.get('portfolio', []):
        score = p.get('final_score', p.get('total_score', 0))
        flags = ' '.join(f"[{f}]" for f in p.get('risk_flags', [])) if p.get('risk_flags') else ''
        lines.append(
            f"> **{p['rank']}. {p['name']}** ({p['code']}) "
            f"| Score: {score} | PE: {p.get('pe_est', '-')} | ROE: {p.get('roe_avg', '-')}% "
            f"| Weight: {p.get('weight', '-')}% {flags}"
        )

    lines.extend([
        "",
        "## Observation Pool",
    ])
    for o in r.get('observation_pool', [])[:5]:
        lines.append(f"> {o['name']}({o['code']}) Score={o.get('final_score', o.get('total_score', '-'))}")

    lines.extend([
        "",
        "*[!] Not investment advice. Invest with caution.*",
    ])

    return '\n'.join(lines)


def push_signal(content, webhook_url):
    """Send Markdown message to WeCom group bot."""
    payload = json.dumps({
        "msgtype": "markdown",
        "markdown": {"content": content}
    }).encode('utf-8')

    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    webhook_url = load_config()
    if not webhook_url:
        print("ERROR: No WeCom webhook URL configured.")
        print("  Set adapters.wechatwork.webhook_url in config, or WECOM_WEBHOOK_URL env var.")
        sys.exit(1)

    if '--test' in sys.argv:
        result = push_signal("A-Stock Screener test message OK", webhook_url)
        print(f"Test result: {result}")
        return

    results = load_results()
    if not results:
        print("ERROR: No screening results found. Run screener_engine.py first.")
        sys.exit(1)

    content = format_markdown(results)
    result = push_signal(content, webhook_url)
    print(f"Push result: {result}")


if __name__ == "__main__":
    main()
