#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener -- Feishu Push
Sends screening results to a Feishu group bot via rich text (post) message.

Usage:
  python send_feishu.py                   # Push latest results
  python send_feishu.py --test            # Send test message
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


def load_config():
    for candidate in [
        Path(__file__).parent.parent / "a-stock-screener-config.json",
        Path.cwd() / "a-stock-screener-config.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
                adapter = cfg.get('adapters', {}).get('feishu', {})
                if adapter.get('enabled'):
                    return adapter.get('webhook_url', ''), adapter.get('secret', '')
    return os.environ.get('FEISHU_WEBHOOK_URL', ''), os.environ.get('FEISHU_SECRET', '')


def sign_payload(secret):
    if not secret:
        return {}
    ts = str(int(time.time()))
    string_to_sign = f"{ts}\n{secret}"
    hmac_code = hmac.new(string_to_sign.encode('utf-8'), digestmod=hashlib.sha256).digest()
    sign = base64.b64encode(hmac_code).decode('utf-8')
    return {"timestamp": ts, "sign": sign}


def load_results():
    for candidate in [
        Path(__file__).parent.parent / "output" / "screener_results.json",
        Path.cwd() / "output" / "screener_results.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)
    return None


def format_post(results):
    r = results
    content = [[{"tag": "text", "text": f"A-Stock Screener | {r.get('run_date', '-')}\n"
                                         f"{r.get('total_scanned',0):,} scanned -> {r.get('after_hard_filter',0)} passed -> {len(r.get('portfolio',[]))} selected"}]]

    for p in r.get('portfolio', []):
        score = p.get('final_score', p.get('total_score', 0))
        content.append([{"tag": "text", "text": f"{p['rank']}. {p['name']}({p['code']}) Score:{score} PE:{p.get('pe_est','-')} ROE:{p.get('roe_avg','-')}% Wt:{p.get('weight','-')}%"}])

    content.append([{"tag": "text", "text": "\nNot investment advice. Invest with caution."}])
    return content


def push_signal(content, webhook_url, secret=''):
    payload = {"msg_type": "post", "content": {"post": {"zh_cn": {"title": "A-Stock Screener", "content": content}}}}
    payload.update(sign_payload(secret))

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(webhook_url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    webhook_url, secret = load_config()
    if not webhook_url:
        print("ERROR: No Feishu webhook URL configured.")
        sys.exit(1)

    if '--test' in sys.argv:
        test_content = [[{"tag": "text", "text": "A-Stock Screener test OK"}]]
        result = push_signal(test_content, webhook_url, secret)
        print(f"Test: {result}")
        return

    results = load_results()
    if not results:
        print("ERROR: No results. Run screener_engine.py first.")
        sys.exit(1)

    content = format_post(results)
    result = push_signal(content, webhook_url, secret)
    print(f"Push: {result}")


if __name__ == "__main__":
    main()
