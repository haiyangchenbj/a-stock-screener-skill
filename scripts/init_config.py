# -*- coding: utf-8 -*-
"""
A-Stock Screener -- Configuration Initializer
Generates default a-stock-screener-config.json.

Usage:
  python init_config.py                       # Generate config in skill root
  python init_config.py /path/to/output       # Generate config in specified dir
"""
import json
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    "screening": {
        "_comment": "Core screening parameters. Adjust capital and thresholds to your situation.",
        "capital": 400000,
        "min_price": 5,
        "max_pledge_ratio": 50,
        "min_roe_years": 2,
        "min_roe_threshold": 10,
        "min_cf_ratio": 0.5,
        "max_rev_cv": 1.0,
        "portfolio_size": 10,
        "max_per_industry": 2,
        "cash_reserve_pct": 9,
        "stop_loss_pct": -8,
        "max_single_weight_pct": 15
    },
    "industries": {
        "_comment": "Industry classification for scoring. growth=+3pts, stable=+2pts, pressured=-2pts, excluded=hard filter.",
        "growth": [
            "半导体", "电子", "新能源", "光伏", "锂电池", "汽车零部件",
            "医疗器械", "生物制品", "化学制药", "CXO", "军工", "航天",
            "计算机设备", "软件开发", "人工智能", "AI", "机器人",
            "自动化", "新材料", "储能", "光伏设备"
        ],
        "stable": [
            "白酒", "食品饮料", "调味品", "乳品", "医药商业",
            "家用电器", "日用化学", "品牌服饰"
        ],
        "pressured": [
            "教育", "传媒", "游戏", "影视", "地产", "建筑装饰"
        ],
        "excluded": [
            "银行", "保险", "房地产开发", "房地产服务", "证券", "多元金融", "信托"
        ]
    },
    "adapters": {
        "wechatwork": {
            "enabled": False,
            "type": "webhook",
            "webhook_url": "",
            "_comment": "WeChat Work group bot Webhook URL"
        },
        "dingtalk": {
            "enabled": False,
            "type": "webhook",
            "webhook_url": "",
            "secret": "",
            "_comment": "DingTalk group bot. Security: sign (fill secret) / keyword ('选股'/'推荐') / IP whitelist"
        },
        "feishu": {
            "enabled": False,
            "type": "webhook",
            "webhook_url": "",
            "secret": "",
            "_comment": "Feishu group bot. Security: signature (fill secret) / keyword / IP whitelist"
        }
    },
    "output": {
        "save_json": True,
        "save_html": True,
        "output_dir": "output",
        "_comment": "Screening results and HTML report are saved in this directory"
    }
}


def main():
    output_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent
    output_file = output_dir / "a-stock-screener-config.json"

    if output_file.exists():
        print(f"[SKIP] Config already exists: {output_file}")
        print("  Delete it first if you want to regenerate.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)

    print(f"[OK] Config generated: {output_file}")
    print()
    print("Configuration guide:")
    print("  1. screening: Adjust capital, thresholds, portfolio size")
    print("  2. industries: Customize growth/stable/pressured/excluded industry lists")
    print("  3. adapters: Fill webhook URLs, set enabled=true to activate push channels")
    print("  4. output: Control JSON/HTML output and directory")
    print()
    print("Scoring model (100 points):")
    print("  D1 Industry & Track:    20 pts (index membership + industry type + growth)")
    print("  D2 Competitive Moat:    20 pts (gross margin + ROE consistency + scale)")
    print("  D3 Financial Quality:   25 pts (ROE + cash flow + margins + stability)")
    print("  D4 Management/Gov:      15 pts (pledge ratio + dividends + index proxy)")
    print("  D5 Shareholder Return:  10 pts (dividend yield + payout + CF coverage)")
    print("  D6 Valuation Gap:       10 pts (PE vs fair PE + momentum)")
    print()
    print("Tier classification:")
    print("  >= 85: Core research pool  |  75-84: Observation pool")
    print("  65-74: Trading watch       |  < 65: Skip")
    print()
    print("[!] This is a screening tool, not investment advice.")


if __name__ == "__main__":
    main()
