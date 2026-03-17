#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener -- DingTalk Push
Sends screening results to a DingTalk group bot with optional HMAC signing.

Usage:
  python send_dingtalk.py                 # Push latest results
  python send_dingtalk.py --test          # Send test message
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


def load_config():
    """Load DingTalk webhook config."""
    for candidate in [
        Path(__file__).parent.parent / "a-stock-screener-config.json",
        Path.cwd() / "a-stock-screener-config.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
                adapter = cfg.get('adapters', {}).get('dingtalk', {})
                if adapter.get('enabled'):
                    return adapter.get('webhook_url', ''), adapter.get('secret', '')
    return os.environ.get('DINGTALK_WEBHOOK_URL', ''), os.environ.get('DINGTALK_SECRET', '')


def sign_url(webhook_url, secret):
    """Add HMAC-SHA256 signature to webhook URL."""
    if not secret:
        return webhook_url
    ts = str(round(time.time() * 1000))
    string_to_sign = f"{ts}\n{secret}"
    hmac_code = hmac.new(secret.encode('utf-8'), string_to_sign.encode('utf-8'), digestmod=hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
    return f"{webhook_url}&timestamp={ts}&sign={sign}"


def load_results():
    for candidate in [
        Path(__file__).parent.parent / "output" / "screener_results.json",
        Path.cwd() / "output" / "screener_results.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)
    return None


def format_markdown(results):
    r = results
    lines = [
        f"# A-Stock Screener | {r.get('run_date', '-')}",
        f"**{r.get('total_scanned', 0):,}** scanned -> **{r.get('after_hard_filter', 0)}** passed -> **{len(r.get('portfolio', []))}** selected",
        "",
    ]
    for p in r.get('portfolio', []):
        score = p.get('final_score', p.get('total_score', 0))
        lines.append(f"**{p['rank']}. {p['name']}**({p['code']}) Score:{score} PE:{p.get('pe_est','-')} ROE:{p.get('roe_avg','-')}% Wt:{p.get('weight','-')}%")
    lines.append("\n*Not investment advice.*")
    return '\n\n'.join(lines)


def push_signal(content, webhook_url, secret=''):
    url = sign_url(webhook_url, secret)
    payload = json.dumps({
        "msgtype": "markdown",
        "markdown": {"title": "A-Stock Screener", "text": content}
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    webhook_url, secret = load_config()
    if not webhook_url:
        print("ERROR: No DingTalk webhook URL configured.")
        sys.exit(1)

    if '--test' in sys.argv:
        result = push_signal("A-Stock Screener test OK", webhook_url, secret)
        print(f"Test: {result}")
        return

    results = load_results()
    if not results:
        print("ERROR: No results. Run screener_engine.py first.")
        sys.exit(1)

    content = format_markdown(results)
    result = push_signal(content, webhook_url, secret)
    print(f"Push: {result}")


if __name__ == "__main__":
    main()
