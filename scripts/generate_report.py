#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener -- HTML Report Generator
==========================================
Reads screener_results.json and generates a visual HTML report.

Usage:
  python generate_report.py                                # Auto-find results
  python generate_report.py /path/to/screener_results.json # Specify input
"""

import json
import sys
from pathlib import Path


def load_results(path=None):
    """Load screening results from JSON."""
    if path and Path(path).exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)

    # Auto-detect
    for candidate in [
        Path(__file__).parent.parent / "output" / "screener_results.json",
        Path.cwd() / "output" / "screener_results.json",
        Path.cwd() / "screener_results.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)

    print("ERROR: Cannot find screener_results.json")
    print("  Run screener_engine.py first, or specify the path as argument.")
    sys.exit(1)


def load_template():
    """Load HTML template."""
    template_path = Path(__file__).parent.parent / "assets" / "report-template.html"
    if template_path.exists():
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()
    return None


def generate_portfolio_js(portfolio):
    """Generate JavaScript portfolio array."""
    items = []
    for p in portfolio:
        sd = p.get('score_detail', {})
        dd = p.get('deep_detail', {})
        items.append(
            f"  {{\n"
            f"    rank: {p['rank']}, code: \"{p['code']}\", name: \"{p['name']}\", "
            f"industry: \"{p['industry']}\", price: {p['price']}, pe: {json.dumps(p['pe_est'])},\n"
            f"    roe: {json.dumps(p['roe_avg'])}, gm: {json.dumps(p['gross_margin'])}, "
            f"cf: {json.dumps(p['cf_ratio'])}, rev_yoy: {json.dumps(p.get('rev_yoy', '-'))}, "
            f"profit_yoy: {json.dumps(p.get('profit_yoy', '-'))}, index: \"{p.get('index', '-')}\",\n"
            f"    d: [{sd.get('d1_industry',0)},{sd.get('d2_moat',0)},{sd.get('d3_financial',0)},"
            f"{sd.get('d4_governance',0)},{sd.get('d5_return',0)},{sd.get('d6_valuation',0)}], "
            f"deep_adj: {sd.get('deep_adj',0)}, total: {p['total_score']}, final: {p['final_score']},\n"
            f"    risks: {json.dumps(p.get('risk_flags', []))}, buy: \"{p.get('buy_note', '')}\",\n"
            f"    deep: {{alr: {dd.get('asset_liability_ratio', 0)}, "
            f"cf_pct: {dd.get('cf_to_profit_pct', 0) / 100 if dd.get('cf_to_profit_pct') else 0}, "
            f"npm: {dd.get('net_margin_latest', 0)}, roa: {dd.get('roa_latest', 0)}}},\n"
            f"    weight: {p['weight']}, shares: {p['shares']}, cost: {p['cost']}\n"
            f"  }}"
        )
    return "[\n" + ",\n".join(items) + "\n]"


def generate_observe_js(observe):
    """Generate JavaScript observe array."""
    items = []
    for o in observe:
        items.append(
            f"  {{code:\"{o['code']}\", name:\"{o['name']}\", industry:\"{o['industry']}\", "
            f"price:{o['price']}, pe:{json.dumps(o['pe_est'])}, roe:{json.dumps(o['roe_avg'])}, "
            f"total:{o['total_score']}, final:{o['final_score']}}}"
        )
    return "[\n" + ",\n".join(items) + "\n]"


def generate_html(results):
    """Generate complete HTML report."""
    r = results
    portfolio = r.get('portfolio', [])
    observe = r.get('observation_pool', [])
    tiers = r.get('tier_classification', {})

    # Calculate summary stats
    total_invested = r.get('total_invested', 0)
    cash = r.get('cash_reserve', 0)
    capital = r.get('capital', 400000)
    avg_score = sum(p['total_score'] for p in portfolio) / len(portfolio) if portfolio else 0
    industries = set(p['industry'] for p in portfolio)

    portfolio_js = generate_portfolio_js(portfolio)
    observe_js = generate_observe_js(observe)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>A-Stock Screener v5 | Three-Layer System</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; background: #0a0e1a; color: #e0e6f0; line-height: 1.6; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
  .header {{ text-align: center; padding: 40px 0 30px; border-bottom: 1px solid rgba(255,255,255,0.08); }}
  .header h1 {{ font-size: 28px; font-weight: 700; color: #fff; letter-spacing: 1px; }}
  .header .subtitle {{ font-size: 14px; color: #8892a8; margin-top: 8px; }}
  .header .version-tag {{ display: inline-block; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: #fff; padding: 4px 14px; border-radius: 20px; font-size: 12px; margin-top: 12px; }}
  .header .meta {{ margin-top: 12px; font-size: 13px; color: #6b7589; }}
  .section {{ margin-top: 32px; }}
  .section-title {{ font-size: 18px; font-weight: 600; color: #c9d1e0; padding-bottom: 10px; border-bottom: 2px solid rgba(102,126,234,0.3); margin-bottom: 16px; display: flex; align-items: center; gap: 10px; }}
  .section-title .badge {{ font-size: 11px; background: rgba(102,126,234,0.2); color: #8da0e6; padding: 2px 10px; border-radius: 12px; }}
  .summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 16px 0; }}
  .summary-card {{ background: rgba(255,255,255,0.04); border-radius: 10px; padding: 16px; text-align: center; }}
  .summary-card .big {{ font-size: 26px; font-weight: 800; color: #fff; }}
  .summary-card .desc {{ font-size: 12px; color: #6b7589; margin-top: 4px; }}
  .method-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
  .method-item {{ background: rgba(255,255,255,0.03); border-radius: 8px; padding: 14px; text-align: center; }}
  .method-item .dim-name {{ font-size: 13px; font-weight: 600; color: #c9d1e0; }}
  .method-item .dim-pts {{ font-size: 22px; font-weight: 800; color: #667eea; margin: 4px 0; }}
  .method-item .dim-desc {{ font-size: 11px; color: #6b7589; }}
  .stock-card {{ background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); border-radius: 12px; padding: 20px; margin-bottom: 16px; transition: all 0.2s; }}
  .stock-card:hover {{ background: rgba(255,255,255,0.06); border-color: rgba(102,126,234,0.3); }}
  .card-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }}
  .card-header .left {{ display: flex; align-items: center; gap: 12px; }}
  .card-header .rank {{ width: 32px; height: 32px; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 14px; color: #fff; }}
  .rank-1 {{ background: linear-gradient(135deg, #f5af19, #f12711); }}
  .rank-2 {{ background: linear-gradient(135deg, #667eea, #764ba2); }}
  .rank-3 {{ background: linear-gradient(135deg, #11998e, #38ef7d); }}
  .rank-default {{ background: rgba(255,255,255,0.1); }}
  .card-header .name {{ font-size: 18px; font-weight: 700; color: #fff; }}
  .card-header .code {{ font-size: 13px; color: #8892a8; margin-left: 4px; }}
  .card-header .industry-tag {{ font-size: 11px; background: rgba(56,239,125,0.12); color: #38ef7d; padding: 2px 10px; border-radius: 10px; }}
  .card-header .score-box {{ text-align: right; }}
  .card-header .final-score {{ font-size: 28px; font-weight: 800; }}
  .score-high {{ color: #38ef7d; }}
  .score-mid {{ color: #f5af19; }}
  .score-low {{ color: #f56565; }}
  .card-header .score-label {{ font-size: 11px; color: #6b7589; }}
  .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; margin-bottom: 14px; }}
  .metric {{ background: rgba(255,255,255,0.03); border-radius: 8px; padding: 10px 12px; }}
  .metric .label {{ font-size: 11px; color: #6b7589; }}
  .metric .value {{ font-size: 16px; font-weight: 700; color: #c9d1e0; margin-top: 2px; }}
  .metric .value.good {{ color: #38ef7d; }}
  .metric .value.warn {{ color: #f5af19; }}
  .dim-bars {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; }}
  .dim-bar {{ flex: 1; min-width: 80px; }}
  .dim-bar .dim-label {{ font-size: 10px; color: #6b7589; margin-bottom: 3px; white-space: nowrap; }}
  .dim-bar .bar-track {{ height: 6px; background: rgba(255,255,255,0.06); border-radius: 3px; overflow: hidden; }}
  .dim-bar .bar-fill {{ height: 100%; border-radius: 3px; }}
  .dim-bar .dim-score {{ font-size: 10px; color: #8892a8; margin-top: 2px; text-align: right; }}
  .card-footer {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }}
  .risk-flag {{ font-size: 11px; background: rgba(245,101,101,0.15); color: #f56565; padding: 2px 10px; border-radius: 10px; }}
  .buy-note {{ font-size: 12px; color: #8da0e6; font-style: italic; }}
  .position-info {{ font-size: 12px; color: #6b7589; }}
  .deep-detail {{ font-size: 12px; color: #6b7589; margin-top: 8px; display: flex; gap: 16px; flex-wrap: wrap; }}
  .obs-table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
  .obs-table th {{ text-align: left; font-size: 12px; color: #6b7589; padding: 8px 12px; border-bottom: 1px solid rgba(255,255,255,0.06); }}
  .obs-table td {{ padding: 10px 12px; font-size: 13px; border-bottom: 1px solid rgba(255,255,255,0.03); }}
  .discipline {{ background: rgba(102,126,234,0.08); border: 1px solid rgba(102,126,234,0.2); border-radius: 12px; padding: 24px; margin-top: 20px; }}
  .discipline h3 {{ color: #8da0e6; font-size: 16px; margin-bottom: 12px; }}
  .discipline ol {{ padding-left: 20px; }}
  .discipline li {{ margin-bottom: 10px; font-size: 14px; color: #c9d1e0; }}
  .discipline .sell-list {{ margin-top: 8px; padding-left: 20px; list-style: disc; }}
  .discipline .sell-list li {{ font-size: 13px; color: #8892a8; margin-bottom: 4px; }}
  .disclaimer {{ text-align: center; padding: 30px 0; margin-top: 30px; border-top: 1px solid rgba(255,255,255,0.06); font-size: 12px; color: #4a5568; }}
  @media (max-width: 768px) {{
    .method-grid {{ grid-template-columns: repeat(2, 1fr); }}
    .metrics {{ grid-template-columns: repeat(3, 1fr); }}
  }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>A-Stock Screener</h1>
    <div class="subtitle">Three Layers: Hard Filter &rarr; 100-Point Six-Dimension Scoring &rarr; Buy Discipline</div>
    <div class="version-tag">v5 | Practical Investment Framework</div>
    <div class="meta">Date: {r.get('run_date', '-')} | Capital: {capital/10000:.0f}W CNY | Non-financial, non-RE</div>
  </div>

  <div class="section">
    <div class="section-title">Scoring Model <span class="badge">100 Points</span></div>
    <div class="method-grid">
      <div class="method-item"><div class="dim-name">Industry & Track</div><div class="dim-pts">20</div><div class="dim-desc">Market space, concentration, policy</div></div>
      <div class="method-item"><div class="dim-name">Competitive Moat</div><div class="dim-pts">20</div><div class="dim-desc">Margins, pricing power, ROE</div></div>
      <div class="method-item"><div class="dim-name">Financial Quality</div><div class="dim-pts">25</div><div class="dim-desc">ROE/ROIC, cash flow, margins</div></div>
      <div class="method-item"><div class="dim-name">Management</div><div class="dim-pts">15</div><div class="dim-desc">Pledge, dividends, governance</div></div>
      <div class="method-item"><div class="dim-name">Shareholder Return</div><div class="dim-pts">10</div><div class="dim-desc">Yield, payout, buyback</div></div>
      <div class="method-item"><div class="dim-name">Valuation Gap</div><div class="dim-pts">10</div><div class="dim-desc">PE vs fair PE, catalysts</div></div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Three-Layer Screening Funnel</div>
    <div class="summary-grid">
      <div class="summary-card"><div class="big">{r.get('total_scanned', 0):,}</div><div class="desc">Total A-Share Scanned</div></div>
      <div class="summary-card"><div class="big" style="color:#f5af19;">{r.get('after_hard_filter', 0):,}</div><div class="desc">Passed Hard Filter ({r.get('after_hard_filter',0)/max(r.get('total_scanned',1),1)*100:.1f}%)</div></div>
      <div class="summary-card"><div class="big" style="color:#667eea;">{tiers.get('core', tiers.get('core_pool_75plus', 0))}</div><div class="desc">Core Pool (&ge;75pts)</div></div>
      <div class="summary-card"><div class="big" style="color:#38ef7d;">{len(portfolio)}</div><div class="desc">Final Portfolio</div></div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Portfolio Summary</div>
    <div class="summary-grid">
      <div class="summary-card"><div class="big">{total_invested:,.0f}</div><div class="desc">Invested (CNY)</div></div>
      <div class="summary-card"><div class="big">{cash:,.0f}</div><div class="desc">Cash ({cash/capital*100:.1f}%)</div></div>
      <div class="summary-card"><div class="big" style="color:#38ef7d;">{avg_score:.1f}</div><div class="desc">Avg Total Score</div></div>
      <div class="summary-card"><div class="big">{len(industries)}</div><div class="desc">Industries Covered</div></div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Core Pool &mdash; Recommended Portfolio <span class="badge">Top {len(portfolio)}</span></div>
    <div id="portfolio-cards"></div>
  </div>

  <div class="section">
    <div class="section-title">Observation Pool <span class="badge">Await Confirmation</span></div>
    <table class="obs-table">
      <thead><tr><th>Code</th><th>Name</th><th>Industry</th><th>Price</th><th>PE</th><th>ROE%</th><th>Total</th><th>Final</th></tr></thead>
      <tbody id="obs-body"></tbody>
    </table>
  </div>

  <div class="section">
    <div class="section-title">Buy Discipline <span class="badge">Layer 3</span></div>
    <div class="discipline">
      <h3>Three Iron Rules</h3>
      <ol>
        <li><strong>Don't go heavy when the narrative is hottest</strong> &mdash; Good companies get bought into expensive ones. Even the best stock will suffer valuation drawdowns when expectations are maxed out.</li>
        <li><strong>Build in 3 tranches</strong> &mdash; First: get on board (probe position). Second: wait for earnings confirmation (add). Third: wait for market dislocation or trend strengthening (fill).</li>
        <li><strong>Write your sell conditions BEFORE buying</strong> &mdash;
          <ul class="sell-list">
            <li>Core product growth below expectations for 2 consecutive quarters</li>
            <li>Gross margin deterioration without explanation</li>
            <li>Accounts receivable / inventory significantly worsening</li>
            <li>Major management behavior deviation</li>
            <li>Industry competitive structure broken</li>
          </ul>
        </li>
      </ol>
      <div style="margin-top:16px; padding:12px; background:rgba(245,101,101,0.1); border-radius:8px; font-size:13px; color:#f5af19;">
        <strong>Stop-loss:</strong> -8% per stock &nbsp;|&nbsp; <strong>Position limit:</strong> Max 15% per stock, min 9% cash
      </div>
    </div>
  </div>

  <div class="section" style="text-align:center; padding:30px 0;">
    <div style="font-size:18px; color:#667eea; font-weight:600; line-height:2;">
      Does the industry have wind?<br>
      Does the company have roots?<br>
      Is the profit real gold?<br>
      Is the price in a pit?
    </div>
    <div style="font-size:12px; color:#4a5568; margin-top:12px;">
      The most overlooked are lines 2 and 3. Many great stocks aren't the "sexiest" — they're the ones with deepest roots and hardest cash flow.
    </div>
  </div>

  <div class="disclaimer">
    This is a quantitative screening tool, not investment advice. Invest with caution.<br>
    Data: akshare (Eastmoney/THS public data) | Generated: {r.get('run_date', '-')}
  </div>
</div>

<script>
const portfolio = {portfolio_js};
const observe = {observe_js};
const dimLabels = ['Industry', 'Moat', 'Financial', 'Governance', 'Return', 'Valuation'];
const dimMax = [20, 20, 25, 15, 10, 10];
const dimColors = ['#667eea', '#764ba2', '#38ef7d', '#f5af19', '#11998e', '#f56565'];

function renderCards() {{
  const container = document.getElementById('portfolio-cards');
  portfolio.forEach(p => {{
    const rankClass = p.rank <= 3 ? `rank-${{p.rank}}` : 'rank-default';
    const scoreClass = p.final >= 85 ? 'score-high' : (p.final >= 75 ? 'score-mid' : 'score-low');
    let risksHtml = p.risks.length > 0
      ? p.risks.map(r => `<span class="risk-flag">${{r}}</span>`).join('')
      : '<span style="font-size:11px;color:#38ef7d;">No risk flags</span>';
    let dimBars = '';
    for (let i = 0; i < 6; i++) {{
      const pct = (p.d[i] / dimMax[i] * 100).toFixed(0);
      dimBars += `<div class="dim-bar"><div class="dim-label">${{dimLabels[i]}}</div><div class="bar-track"><div class="bar-fill" style="width:${{pct}}%;background:${{dimColors[i]}}"></div></div><div class="dim-score">${{p.d[i]}}/${{dimMax[i]}}</div></div>`;
    }}
    const cfClass = p.cf >= 1.0 ? 'good' : (p.cf >= 0.7 ? '' : 'warn');
    const roeClass = p.roe >= 25 ? 'good' : (p.roe >= 15 ? '' : 'warn');
    const gmClass = p.gm >= 60 ? 'good' : (p.gm >= 30 ? '' : 'warn');
    container.innerHTML += `
    <div class="stock-card">
      <div class="card-header">
        <div class="left">
          <div class="rank ${{rankClass}}">${{p.rank}}</div>
          <div>
            <span class="name">${{p.name}}</span>
            <span class="code">${{p.code}}</span>
            <span class="industry-tag">${{p.industry}}</span>
            <span style="font-size:11px;color:#6b7589;margin-left:6px;">${{p.index}}</span>
          </div>
        </div>
        <div class="score-box">
          <div class="final-score ${{scoreClass}}">${{p.final}}</div>
          <div class="score-label">Final (total ${{p.total}} ${{p.deep_adj >= 0 ? '+' : ''}}${{p.deep_adj}})</div>
        </div>
      </div>
      <div class="metrics">
        <div class="metric"><div class="label">Price</div><div class="value">${{p.price.toFixed(2)}}</div></div>
        <div class="metric"><div class="label">PE</div><div class="value">${{p.pe}}x</div></div>
        <div class="metric"><div class="label">3Y ROE</div><div class="value ${{roeClass}}">${{p.roe}}%</div></div>
        <div class="metric"><div class="label">Gross Margin</div><div class="value ${{gmClass}}">${{p.gm}}%</div></div>
        <div class="metric"><div class="label">CF/Profit</div><div class="value ${{cfClass}}">${{p.cf}}x</div></div>
        <div class="metric"><div class="label">Rev Growth</div><div class="value">${{p.rev_yoy}}%</div></div>
        <div class="metric"><div class="label">Profit Growth</div><div class="value">${{p.profit_yoy}}%</div></div>
        <div class="metric"><div class="label">Net Margin</div><div class="value">${{p.deep.npm}}%</div></div>
      </div>
      <div class="dim-bars">${{dimBars}}</div>
      <div class="deep-detail">
        <span>Debt Ratio: ${{p.deep.alr}}%</span>
        <span>CF/Profit: ${{(p.deep.cf_pct*100).toFixed(0)}}%</span>
        <span>ROA: ${{p.deep.roa}}%</span>
      </div>
      <div class="card-footer" style="margin-top:10px;">
        <div style="display:flex;gap:6px;flex-wrap:wrap;">${{risksHtml}}</div>
        <div class="buy-note">${{p.buy}}</div>
        <div class="position-info">Weight ${{p.weight}}% | ${{p.shares}} shares | ${{p.cost.toLocaleString()}} CNY</div>
      </div>
    </div>`;
  }});
}}

function renderObserve() {{
  const tbody = document.getElementById('obs-body');
  observe.forEach(o => {{
    const sc = o.final >= 85 ? 'score-high' : (o.final >= 75 ? 'score-mid' : '');
    tbody.innerHTML += `<tr><td style="color:#8892a8;">${{o.code}}</td><td style="color:#fff;font-weight:600;">${{o.name}}</td><td>${{o.industry}}</td><td>${{o.price.toFixed(2)}}</td><td>${{o.pe}}x</td><td>${{o.roe}}%</td><td>${{o.total}}</td><td class="${{sc}}" style="font-weight:700;">${{o.final}}</td></tr>`;
  }});
}}

renderCards();
renderObserve();
</script>
</body>
</html>"""

    return html


def main():
    input_path = sys.argv[1] if len(sys.argv) > 1 else None
    results = load_results(input_path)
    html = generate_html(results)

    # Output
    out_dir = Path(__file__).parent.parent / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "report.html"

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"[OK] Report generated: {out_path}")
    print(f"  Open in browser to view the visual report.")


if __name__ == "__main__":
    main()
