# A-Stock Screener — A-Share Practical Stock Screening System

**Scan the entire A-share market, systematically filter and score every company, and output a ready-to-act investment portfolio with buy/sell discipline.**

This is a [CodeBuddy/WorkBuddy Skill](https://www.codebuddy.cn) that implements a three-layer practical investment framework designed by experienced investors for the China A-share market.

## Three-Layer Architecture

```
Layer 1: Hard Filter (10 gates)
  11,675 stocks → ~791 survivors (6.8% pass rate)
  ├─ Remove: ST / new IPO / delisting
  ├─ Remove: Banks, insurance, real estate, brokers
  ├─ Require: 2+ years profitable, ROE≥10% for 2+ years
  ├─ Require: Cash flow / profit ≥ 50%
  ├─ Require: Revenue stability (no cliff swings)
  ├─ Remove: Penny stocks (< ¥5)
  ├─ Remove: High pledge (> 50%)
  └─ Require: Major index member OR ROE > 15%

Layer 2: 100-Point Six-Dimension Scoring
  ├─ D1 Industry & Track (20 pts)
  ├─ D2 Competitive Moat (20 pts)
  ├─ D3 Financial Quality (25 pts)  ← Most important
  ├─ D4 Management & Governance (15 pts)
  ├─ D5 Shareholder Returns (10 pts)
  └─ D6 Valuation Gap (10 pts)

Layer 3: Deep Analysis + Portfolio
  ├─ Top 25 → individual deep financial analysis (86 indicators)
  ├─ Score adjustment ±5 points
  ├─ Sector-diversified top 10 portfolio
  ├─ Position sizing with cash reserve
  └─ Buy discipline + sell triggers
```

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Initialize Config (Optional)

```bash
python scripts/init_config.py
```

This generates `a-stock-screener-config.json` with adjustable parameters for capital, thresholds, industry preferences, and push channels.

### 3. Run

```bash
# One-click: screening + HTML report
python run_screener.py

# Or step by step:
python scripts/screener_engine.py    # Screening only
python scripts/generate_report.py    # Report from existing results
```

Or tell CodeBuddy/WorkBuddy: "帮我选股" / "跑一遍A股筛选" / "run screener"

### 4. View Results

- **JSON**: `output/screener_results.json` — structured data for further analysis
- **HTML**: `output/report.html` — visual dark-theme report with score breakdowns

## Configuration

Edit `a-stock-screener-config.json`:

| Section | Key Parameters |
|---------|---------------|
| `screening` | `capital` (投资资金), `portfolio_size`, `cash_reserve_pct`, `stop_loss_pct` |
| `industries` | `growth` (+3pts), `stable` (+2pts), `pressured` (-2pts), `excluded` (filtered out) |
| `adapters` | `wechatwork`, `dingtalk`, `feishu` webhook configs |
| `output` | `save_json`, `save_html`, `output_dir` |

## Push Channels

| Channel | Script | Setup |
|---------|--------|-------|
| WeChat Work | `scripts/send_wecom.py` | Group → Bot → Custom → Copy Webhook URL |
| DingTalk | `scripts/send_dingtalk.py` | Group → Smart Assistant → Add Bot → Custom |
| Feishu | `scripts/send_feishu.py` | Group → Bot → Add Bot → Custom |

## Data Sources

All data from **akshare** (free, no API key):

| Data | API | Purpose |
|------|-----|---------|
| Earnings (3-5 years) | `stock_yjbb_em` | ROE, revenue, profit, cash flow |
| Real-time prices | `stock_zh_a_spot` | Current price, volume |
| Index constituents | `index_stock_cons_csindex` | Quality gate |
| Dividends | `stock_fhps_em` | Yield, payout ratio |
| Pledge | `stock_gpzy_pledge_ratio_em` | Governance risk |
| Deep indicators | `stock_financial_analysis_indicator` | 86-column per-stock analysis |

## Environment Requirements

- **Python**: 3.8+
- **Dependencies**: akshare, pandas, numpy
- **Network**: Access to Eastmoney/THS APIs (may be slow in some corporate networks)
- **Runtime**: Full screening takes 3-5 minutes (deep analysis fetches individual stocks sequentially)
- **OS**: Windows / macOS / Linux

## Project Structure

```
a-stock-screener-skill/
├── SKILL.md                          # Skill definition for CodeBuddy/WorkBuddy
├── run_screener.py                   # One-click entry (screen + report)
├── scripts/
│   ├── screener_engine.py            # Core three-layer screening engine
│   ├── generate_report.py            # HTML report generator
│   ├── init_config.py                # Config initializer
│   ├── send_wecom.py                 # WeChat Work push
│   ├── send_dingtalk.py              # DingTalk push (HMAC signing)
│   └── send_feishu.py                # Feishu push (rich text)
├── output/                           # Generated results (gitignored)
│   ├── screener_results.json
│   └── report.html
├── a-stock-screener-config.json      # Your config (gitignored)
├── requirements.txt
├── LICENSE
├── CONTRIBUTING.md
└── README.md
```

## Disclaimer

This is a quantitative screening tool, **not investment advice**. The scoring model uses publicly available financial data and rule-based heuristics. Always combine with:
- Industry-specific research
- Individual company deep dives
- Your own risk tolerance assessment

Invest with caution. Past performance does not guarantee future results.

## License

MIT License - see [LICENSE](LICENSE)
