#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A-Stock Screener Engine v5
===========================
Three-layer architecture: Hard Filter -> 100-Point Six-Dimension Scoring -> Buy Discipline

Scoring Model (100 points):
  D1. Industry & Track Position  20 pts
  D2. Competitive Moat           20 pts
  D3. Financial Quality          25 pts
  D4. Management & Governance    15 pts
  D5. Shareholder Returns        10 pts
  D6. Valuation & Expectation    10 pts

Data source: akshare (free, no API key required)

Usage:
  python screener_engine.py                               # Use default config
  python screener_engine.py /path/to/config.json          # Use custom config
"""

import akshare as ak
import pandas as pd
import numpy as np
import json
import time
import sys
import warnings
from datetime import datetime
from pathlib import Path

warnings.filterwarnings('ignore')
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)


# ========================================================================
# CONFIG
# ========================================================================

def load_config(config_path=None):
    """Load config from file or use defaults."""
    if config_path and Path(config_path).exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    # Try auto-detect
    for candidate in [
        Path(__file__).parent.parent / "a-stock-screener-config.json",
        Path.cwd() / "a-stock-screener-config.json",
    ]:
        if candidate.exists():
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)

    # Fallback to hardcoded defaults
    return {
        "screening": {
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
            "max_single_weight_pct": 15,
        },
        "industries": {
            "growth": ["半导体", "电子", "新能源", "光伏", "锂电池", "汽车零部件",
                       "医疗器械", "生物制品", "化学制药", "CXO", "军工", "航天",
                       "计算机设备", "软件开发", "人工智能", "AI", "机器人",
                       "自动化", "新材料", "储能", "光伏设备"],
            "stable": ["白酒", "食品饮料", "调味品", "乳品", "医药商业",
                       "家用电器", "日用化学", "品牌服饰"],
            "pressured": ["教育", "传媒", "游戏", "影视", "地产", "建筑装饰"],
            "excluded": ["银行", "保险", "房地产开发", "房地产服务", "证券", "多元金融", "信托"],
        },
        "output": {"save_json": True, "save_html": True, "output_dir": "output"},
    }


# ========================================================================
# DATA LAYER
# ========================================================================

def safe_fetch(name, fn, fallback=None):
    """Fetch with error handling."""
    try:
        result = fn()
        if result is not None and len(result) > 0:
            print(f"  OK  {name}: {len(result)} rows")
            return result
    except Exception as e:
        print(f"  ERR {name}: {str(e)[:80]}")
    return fallback


def fetch_all_data():
    """Fetch all required datasets from akshare."""
    data = {}

    print("\n[Data Layer] Fetching multi-dimensional data...")

    # 1. Multi-period earnings (3-5 years)
    print("\n  Fetching 3-year earnings reports...")
    earnings_periods = {}
    for q_label, q_date in [("2024Q3", "20240930"), ("2023Q3", "20230930"), ("2022Q3", "20220930"),
                             ("2024Q4", "20241231"), ("2023Q4", "20231231")]:
        df = safe_fetch(f"Earnings {q_label}", lambda d=q_date: ak.stock_yjbb_em(date=d))
        if df is not None and len(df) > 1000:
            earnings_periods[q_label] = df

    # Determine primary period
    primary_key = None
    for k in ["2024Q4", "2024Q3", "2023Q4"]:
        if k in earnings_periods:
            primary_key = k
            break
    if primary_key is None:
        print("  FATAL: Cannot fetch any earnings data")
        sys.exit(1)

    print(f"  -> Primary: {primary_key} ({len(earnings_periods[primary_key])} stocks)")
    data['earnings_periods'] = earnings_periods
    data['primary_key'] = primary_key

    # 2. Real-time price
    print("\n  Fetching real-time quotes...")
    data['spot'] = safe_fetch("Real-time quotes (Sina)", lambda: ak.stock_zh_a_spot())

    # 3. Index constituents
    print("\n  Fetching index constituents...")
    csi300_codes = set()
    csi500_codes = set()
    csi1000_codes = set()

    df_tmp = safe_fetch("CSI300", lambda: ak.index_stock_cons_csindex(symbol="000300"))
    if df_tmp is not None:
        csi300_codes = set(df_tmp['成分券代码'].astype(str).str.zfill(6))

    df_tmp = safe_fetch("CSI500", lambda: ak.index_stock_cons_csindex(symbol="000905"))
    if df_tmp is not None:
        csi500_codes = set(df_tmp['成分券代码'].astype(str).str.zfill(6))

    df_tmp = safe_fetch("CSI1000", lambda: ak.index_stock_cons_csindex(symbol="000852"))
    if df_tmp is not None:
        csi1000_codes = set(df_tmp['成分券代码'].astype(str).str.zfill(6))

    data['csi300'] = csi300_codes
    data['csi500'] = csi500_codes
    data['csi1000'] = csi1000_codes
    data['all_index'] = csi300_codes | csi500_codes | csi1000_codes

    # 4. Dividend data
    print("\n  Fetching dividend data...")
    data['dividends'] = safe_fetch("Dividends", lambda: ak.stock_fhps_em(date="20241231"))

    # 5. Pledge data
    print("\n  Fetching pledge data...")
    data['pledge'] = safe_fetch("Pledge ratio", lambda: ak.stock_gpzy_pledge_ratio_em())

    # 6. New highs
    print("\n  Fetching momentum signals...")
    new_high_codes = set()
    df_tmp = safe_fetch("52-week highs", lambda: ak.stock_rank_cxg_ths())
    if df_tmp is not None:
        new_high_codes = set(df_tmp['股票代码'].astype(str).str.zfill(6))
    data['new_highs'] = new_high_codes

    return data


# ========================================================================
# NORMALIZE & FEATURE ENGINEERING
# ========================================================================

def normalize_earnings(df):
    """Standardize column names for earnings data."""
    col_map = {
        '股票代码': 'code', '股票简称': 'name',
        '每股收益': 'eps', '营业总收入-营业总收入': 'revenue',
        '营业总收入-同比增长': 'rev_yoy', '营业总收入-季度环比增长': 'rev_qoq',
        '净利润-净利润': 'net_profit', '净利润-同比增长': 'profit_yoy',
        '净利润-季度环比增长': 'profit_qoq',
        '每股净资产': 'bvps', '净资产收益率': 'roe',
        '每股经营现金流量': 'cfps', '销售毛利率': 'gross_margin',
        '所处行业': 'industry',
    }
    out = df.copy()
    for cn, en in col_map.items():
        if cn in out.columns:
            out.rename(columns={cn: en}, inplace=True)
    out['code'] = out['code'].astype(str).str.zfill(6)
    for col in ['eps', 'revenue', 'rev_yoy', 'net_profit', 'profit_yoy',
                'bvps', 'roe', 'cfps', 'gross_margin']:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors='coerce')
    return out


def build_multi_year_features(norm_periods, primary):
    """Construct multi-year features for each stock."""
    print("\n[Feature Engineering] Building multi-period features...")
    features_list = []

    for code in primary['code'].unique():
        features = {'code': code}
        roe_list, rev_yoy_list, cfps_list, eps_list = [], [], [], []
        revenue_list, gross_margin_list = [], []

        for period_key in sorted(norm_periods.keys()):
            pdf = norm_periods[period_key]
            row = pdf[pdf['code'] == code]
            if len(row) == 0:
                continue
            row = row.iloc[0]
            for lst, col in [(roe_list, 'roe'), (rev_yoy_list, 'rev_yoy'),
                             (cfps_list, 'cfps'), (eps_list, 'eps'),
                             (revenue_list, 'revenue'), (gross_margin_list, 'gross_margin')]:
                val = row.get(col)
                if pd.notna(val):
                    lst.append(float(val))

        features['roe_avg'] = np.mean(roe_list) if roe_list else np.nan
        features['roe_min'] = min(roe_list) if roe_list else np.nan
        features['roe_std'] = np.std(roe_list) if len(roe_list) >= 2 else np.nan
        features['roe_years_above_10'] = sum(1 for r in roe_list if r >= 10)
        features['roe_count'] = len(roe_list)

        features['rev_yoy_avg'] = np.mean(rev_yoy_list) if rev_yoy_list else np.nan
        features['rev_yoy_std'] = np.std(rev_yoy_list) if len(rev_yoy_list) >= 2 else np.nan
        features['has_rev_cliff'] = 1 if (rev_yoy_list and (max(rev_yoy_list) - min(rev_yoy_list)) > 80) else 0

        features['profit_positive_years'] = sum(1 for e in eps_list if e > 0)
        features['eps_count'] = len(eps_list)

        if cfps_list and eps_list and len(cfps_list) == len(eps_list):
            total_cf = sum(cfps_list)
            total_eps = sum(eps_list)
            features['cf_to_profit_ratio'] = total_cf / total_eps if total_eps > 0 else 0
        else:
            features['cf_to_profit_ratio'] = np.nan

        features['gross_margin_avg'] = np.mean(gross_margin_list) if gross_margin_list else np.nan
        features['gross_margin_std'] = np.std(gross_margin_list) if len(gross_margin_list) >= 2 else np.nan

        if len(revenue_list) >= 2 and np.mean(revenue_list) > 0:
            features['rev_cv'] = np.std(revenue_list) / abs(np.mean(revenue_list))
        else:
            features['rev_cv'] = np.nan

        features_list.append(features)

    mf_df = pd.DataFrame(features_list)
    print(f"  Multi-period features: {len(mf_df)} stocks")
    return mf_df


# ========================================================================
# LAYER 1: HARD FILTER
# ========================================================================

def hard_filter(primary, mf_df, data, config):
    """Apply 10 hard filters. Returns filtered DataFrame."""
    cfg = config.get('screening', {})
    industries = config.get('industries', {})

    print("\n" + "=" * 100)
    print("  [Layer 1] Hard Filter -- Better to miss 10 hot stocks than keep 1 bad one")
    print("=" * 100)

    # Merge spot prices
    spot = data.get('spot')
    if spot is not None:
        spot_copy = spot.copy()
        spot_copy['code_clean'] = spot_copy['代码'].astype(str).str.replace(r'^(sh|sz|bj)', '', regex=True)
        spot_lookup = {}
        for _, r in spot_copy.iterrows():
            spot_lookup[r['code_clean']] = {
                'price': pd.to_numeric(r.get('最新价'), errors='coerce'),
                'amount': pd.to_numeric(r.get('成交额'), errors='coerce'),
            }
        primary['price'] = primary['code'].map(lambda x: spot_lookup.get(x, {}).get('price', np.nan))
        primary['amount'] = primary['code'].map(lambda x: spot_lookup.get(x, {}).get('amount', np.nan))

    # Merge multi-year features
    primary = primary.merge(mf_df, on='code', how='left')
    initial_count = len(primary)
    df = primary.copy()

    # Filter 1: ST / new IPO / delisting
    df = df[~df['name'].str.contains('ST|\\*ST|退市|N|C', na=False, regex=True)]
    print(f"  Remove ST/new IPO: {initial_count} -> {len(df)}")

    # Filter 2: Valid price
    df = df[df['price'].notna() & (df['price'] > 0)]
    print(f"  Valid price: -> {len(df)}")

    # Filter 3: Exclude financial/real estate
    excluded = industries.get('excluded', [])
    if 'industry' in df.columns and excluded:
        before = len(df)
        df = df[~df['industry'].isin(excluded)]
        print(f"  Exclude finance/RE: -> {len(df)} (removed {before - len(df)})")

    # Filter 4: At least 2 years profitable
    min_profitable = cfg.get('min_roe_years', 2)
    df = df[df['profit_positive_years'] >= min_profitable]
    print(f"  >= {min_profitable} years profitable: -> {len(df)}")

    # Filter 5: ROE consistency
    min_roe_years = cfg.get('min_roe_years', 2)
    df = df[df['roe_years_above_10'] >= min_roe_years]
    print(f"  ROE>=10% at least {min_roe_years} years: -> {len(df)}")

    # Filter 6: Cash flow quality
    min_cf = cfg.get('min_cf_ratio', 0.5)
    df = df[(df['cf_to_profit_ratio'] >= min_cf) | (df['cf_to_profit_ratio'].isna())]
    print(f"  CF/profit>={min_cf*100:.0f}%: -> {len(df)}")

    # Filter 7: Revenue stability
    max_cv = cfg.get('max_rev_cv', 1.0)
    df = df[(df['rev_cv'] < max_cv) | (df['rev_cv'].isna())]
    print(f"  Revenue stability (CV<{max_cv}): -> {len(df)}")

    # Filter 8: Penny stock
    min_price = cfg.get('min_price', 5)
    df = df[df['price'] >= min_price]
    print(f"  Price>={min_price}: -> {len(df)}")

    # Filter 9: Pledge
    pledge_df = data.get('pledge')
    max_pledge = cfg.get('max_pledge_ratio', 50)
    if pledge_df is not None:
        pledge_df['股票代码'] = pledge_df['股票代码'].astype(str).str.zfill(6)
        pledge_df['质押比例'] = pd.to_numeric(pledge_df['质押比例'], errors='coerce')
        high_pledge_codes = set(pledge_df[pledge_df['质押比例'] > max_pledge]['股票代码'])
        before = len(df)
        df = df[~df['code'].isin(high_pledge_codes)]
        print(f"  Pledge<{max_pledge}%: -> {len(df)} (removed {before - len(df)})")

    # Filter 10: Quality gate (index member or ROE>15%)
    all_index = data.get('all_index', set())
    in_index = df['code'].isin(all_index)
    high_roe = df['roe_avg'] > 15
    df = df[in_index | high_roe]
    print(f"  Index member or ROE>15%: -> {len(df)}")

    passed = len(df)
    print(f"\n  Hard filter result: {initial_count} -> {passed} (pass rate {passed/initial_count*100:.1f}%)")

    return df, initial_count, passed


# ========================================================================
# LAYER 2: SIX-DIMENSION SCORING
# ========================================================================

def score_all(df, data, config):
    """Score all stocks on 6 dimensions."""
    industries = config.get('industries', {})
    csi300 = data.get('csi300', set())
    csi500 = data.get('csi500', set())
    csi1000 = data.get('csi1000', set())
    pledge_df = data.get('pledge')
    div_df = data.get('dividends')
    new_highs = data.get('new_highs', set())
    primary_key = data.get('primary_key', '2024Q3')

    growth_ind = industries.get('growth', [])
    stable_ind = industries.get('stable', [])
    pressured_ind = industries.get('pressured', [])

    print("\n" + "=" * 100)
    print("  [Layer 2] 100-Point Six-Dimension Scoring")
    print("=" * 100)

    df = df.copy()

    # --- D1: Industry & Track (20pts) ---
    def score_d1(row):
        s = 10
        code, ind = row['code'], str(row.get('industry', ''))
        if code in csi300: s += 5
        elif code in csi500: s += 3
        elif code in csi1000: s += 1
        for gi in growth_ind:
            if gi in ind: s += 3; break
        for si in stable_ind:
            if si in ind: s += 2; break
        for pi in pressured_ind:
            if pi in ind: s -= 2; break
        rev = row.get('rev_yoy_avg')
        if pd.notna(rev) and rev > 20: s += 2
        elif pd.notna(rev) and rev > 10: s += 1
        return min(max(s, 0), 20)

    df['d1_industry'] = df.apply(score_d1, axis=1)
    print(f"  D1 Industry(20): mean={df['d1_industry'].mean():.1f}, median={df['d1_industry'].median():.1f}")

    # --- D2: Competitive Moat (20pts) ---
    def score_d2(row):
        s = 8
        gm = row.get('gross_margin_avg')
        if pd.notna(gm):
            if gm > 60: s += 5
            elif gm > 40: s += 3
            elif gm > 25: s += 1
        gm_std = row.get('gross_margin_std')
        if pd.notna(gm_std):
            if gm_std < 3: s += 3
            elif gm_std < 6: s += 2
            elif gm_std < 10: s += 1
        roe_min = row.get('roe_min')
        roe_avg = row.get('roe_avg')
        if pd.notna(roe_min) and roe_min > 15: s += 3
        elif pd.notna(roe_avg) and roe_avg > 18: s += 2
        if row['code'] in csi300: s += 1
        return min(max(s, 0), 20)

    df['d2_moat'] = df.apply(score_d2, axis=1)
    print(f"  D2 Moat(20):     mean={df['d2_moat'].mean():.1f}, median={df['d2_moat'].median():.1f}")

    # --- D3: Financial Quality (25pts) ---
    def score_d3(row):
        s = 10
        roe = row.get('roe_avg')
        if pd.notna(roe):
            if roe > 25: s += 4
            elif roe > 18: s += 3
            elif roe > 12: s += 2
        if pd.notna(row.get('roe_std')) and row['roe_std'] < 3: s += 1
        gm = row.get('gross_margin_avg')
        if pd.notna(gm):
            if gm > 50: s += 2
            elif gm > 30: s += 1
        if pd.notna(row.get('gross_margin_std')) and row['gross_margin_std'] < 3: s += 1
        cf = row.get('cf_to_profit_ratio')
        if pd.notna(cf):
            if cf > 1.0: s += 4
            elif cf > 0.8: s += 3
            elif cf > 0.6: s += 1
            elif cf < 0.3: s -= 2
        p_yoy = row.get('profit_yoy_avg')
        r_yoy = row.get('rev_yoy_avg')
        if pd.notna(p_yoy) and pd.notna(r_yoy):
            if p_yoy > r_yoy and p_yoy > 15: s += 2
            if p_yoy > 200 and r_yoy < 10: s -= 2
        cv = row.get('rev_cv')
        if pd.notna(cv):
            if cv < 0.15: s += 1
            elif cv > 0.5: s -= 1
        return min(max(s, 0), 25)

    df['d3_financial'] = df.apply(score_d3, axis=1)
    print(f"  D3 Financial(25): mean={df['d3_financial'].mean():.1f}, median={df['d3_financial'].median():.1f}")

    # --- D4: Governance (15pts) ---
    def score_d4(row):
        s = 8
        code = row['code']
        if pledge_df is not None:
            pr = pledge_df[pledge_df['股票代码'] == code]
            if len(pr) > 0:
                ratio = pd.to_numeric(pr.iloc[0]['质押比例'], errors='coerce')
                if pd.notna(ratio):
                    if ratio < 5: s += 3
                    elif ratio < 15: s += 2
                    elif ratio >= 30: s -= 2
            else:
                s += 2
        if div_df is not None:
            dr = div_df[div_df['代码'].astype(str).str.zfill(6) == code]
            if len(dr) > 0:
                d_ratio = pd.to_numeric(dr.iloc[0].get('现金分红-现金分红比例'), errors='coerce')
                if pd.notna(d_ratio) and d_ratio > 0: s += 3
                elif pd.notna(d_ratio): s += 1
        if code in csi300: s += 1
        return min(max(s, 0), 15)

    df['d4_governance'] = df.apply(score_d4, axis=1)
    print(f"  D4 Governance(15): mean={df['d4_governance'].mean():.1f}, median={df['d4_governance'].median():.1f}")

    # --- D5: Shareholder Returns (10pts) ---
    def score_d5(row):
        s = 3
        code = row['code']
        if div_df is not None:
            dr = div_df[div_df['代码'].astype(str).str.zfill(6) == code]
            if len(dr) > 0:
                dy = pd.to_numeric(dr.iloc[0].get('现金分红-股息率'), errors='coerce')
                if pd.notna(dy):
                    if dy > 3: s += 4
                    elif dy > 2: s += 3
                    elif dy > 1: s += 2
                    elif dy > 0: s += 1
                d_ratio = pd.to_numeric(dr.iloc[0].get('现金分红-现金分红比例'), errors='coerce')
                if pd.notna(d_ratio) and d_ratio > 5: s += 1
        cf = row.get('cf_to_profit_ratio')
        if pd.notna(cf) and cf > 1.0: s += 1
        elif pd.notna(cf) and cf < 0.5: s -= 1
        return min(max(s, 0), 10)

    df['d5_return'] = df.apply(score_d5, axis=1)
    print(f"  D5 Return(10):   mean={df['d5_return'].mean():.1f}, median={df['d5_return'].median():.1f}")

    # --- D6: Valuation (10pts) ---
    def score_d6(row):
        s = 5
        eps, price = row.get('eps'), row.get('price')
        if pd.notna(eps) and pd.notna(price) and eps > 0:
            is_annual = primary_key.endswith('Q4')
            ann_eps = eps if is_annual else eps * 4 / 3
            pe = price / ann_eps
            roe = row.get('roe_avg', 12) if pd.notna(row.get('roe_avg')) else 12
            growth = row.get('profit_yoy_avg', 10) if pd.notna(row.get('profit_yoy_avg')) else 10
            if roe > 20 and growth > 20: fair_pe = 25
            elif roe > 15 and growth > 15: fair_pe = 20
            elif roe > 12: fair_pe = 15
            else: fair_pe = 12
            disc = (fair_pe - pe) / fair_pe
            if disc > 0.3: s += 4
            elif disc > 0.15: s += 3
            elif disc > 0: s += 2
            elif disc > -0.15: pass
            elif disc > -0.3: s -= 1
            else: s -= 2
        if row['code'] in new_highs: s += 1
        return min(max(s, 0), 10)

    df['d6_valuation'] = df.apply(score_d6, axis=1)
    print(f"  D6 Valuation(10): mean={df['d6_valuation'].mean():.1f}, median={df['d6_valuation'].median():.1f}")

    # Total
    df['total_score'] = (df['d1_industry'] + df['d2_moat'] + df['d3_financial']
                         + df['d4_governance'] + df['d5_return'] + df['d6_valuation'])
    df = df.sort_values('total_score', ascending=False)

    # Compute PE
    def calc_pe(row):
        if pd.notna(row.get('eps')) and row['eps'] > 0 and pd.notna(row.get('price')):
            is_annual = primary_key.endswith('Q4')
            ann_eps = row['eps'] if is_annual else row['eps'] * 4 / 3
            return round(row['price'] / ann_eps, 1)
        return np.nan
    df['pe_est'] = df.apply(calc_pe, axis=1)

    print(f"\n  Score stats: max={df['total_score'].max():.0f}, P75={df['total_score'].quantile(0.75):.0f}, "
          f"median={df['total_score'].median():.0f}, P25={df['total_score'].quantile(0.25):.0f}")

    core = df[df['total_score'] >= 75]
    observe = df[(df['total_score'] >= 65) & (df['total_score'] < 75)]
    trade = df[(df['total_score'] >= 55) & (df['total_score'] < 65)]
    skip = df[df['total_score'] < 55]

    print(f"\n  Core pool (>=75):    {len(core)}")
    print(f"  Observe pool (65-74): {len(observe)}")
    print(f"  Trade watch (55-64):  {len(trade)}")
    print(f"  Skip (<55):           {len(skip)}")

    return df, {'core': len(core), 'observe': len(observe), 'trade': len(trade), 'skip': len(skip)}


# ========================================================================
# LAYER 3: DEEP ANALYSIS + PORTFOLIO
# ========================================================================

def deep_analyze_and_build(df, data, config):
    """Fetch deep data for top candidates and build portfolio."""
    cfg = config.get('screening', {})
    capital = cfg.get('capital', 400000)
    portfolio_size = cfg.get('portfolio_size', 10)
    max_per_ind = cfg.get('max_per_industry', 2)
    cash_pct = cfg.get('cash_reserve_pct', 9)
    primary_key = data.get('primary_key', '2024Q3')
    csi300 = data.get('csi300', set())
    csi500 = data.get('csi500', set())
    csi1000 = data.get('csi1000', set())

    print("\n" + "=" * 100)
    print("  [Layer 3] Deep Analysis + Portfolio Construction")
    print("=" * 100)

    top = df.head(25).copy()

    # Fetch detailed financial indicators
    print("\n  Fetching deep financial indicators for top 25...")
    deep_data = {}
    for _, row in top.iterrows():
        code = row['code']
        try:
            detail = ak.stock_financial_analysis_indicator(symbol=code, start_year="2022")
            if detail is not None and len(detail) > 0:
                deep_data[code] = detail
                time.sleep(0.3)
        except:
            pass
    print(f"  Deep data fetched: {len(deep_data)}/{len(top)} stocks")

    # Enhancement scoring
    def enhance(row):
        code = row['code']
        adj, details = 0, {}
        if code not in deep_data:
            return adj, details
        dd = deep_data[code]

        # Asset-liability ratio
        col = '资产负债率(%)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) > 0:
                v = vals.iloc[-1]
                details['asset_liability_ratio'] = round(float(v), 1)
                if v > 70: adj -= 3
                elif v > 60: adj -= 1
                elif v < 30: adj += 1

        # AR turnover
        col = '应收账款周转率(次)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) >= 2 and vals.iloc[-1] < vals.iloc[0] * 0.7:
                adj -= 2
                details['ar_turnover_warning'] = True

        # Inventory turnover
        col = '存货周转率(次)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) >= 2 and vals.iloc[-1] < vals.iloc[0] * 0.7:
                adj -= 1
                details['inventory_warning'] = True

        # CF / profit ratio
        col = '经营现金净流量与净利润的比率(%)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) > 0:
                v = vals.iloc[-1]
                details['cf_to_profit_pct'] = round(float(v), 1)
                if v > 100: adj += 2
                elif v > 80: adj += 1
                elif v < 30: adj -= 2

        # Net margin trend
        col = '销售净利率(%)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) >= 2:
                details['net_margin_latest'] = round(float(vals.iloc[-1]), 1)
                trend = vals.iloc[-1] - vals.iloc[0]
                if trend > 3: adj += 1
                elif trend < -5: adj -= 1

        # ROA
        col = '总资产净利润率(%)'
        if col in dd.columns:
            vals = pd.to_numeric(dd[col], errors='coerce').dropna()
            if len(vals) > 0:
                details['roa_latest'] = round(float(vals.iloc[-1]), 1)

        return adj, details

    adjustments, details_map = {}, {}
    for _, row in top.iterrows():
        a, d = enhance(row)
        adjustments[row['code']] = a
        details_map[row['code']] = d

    top['deep_adj'] = top['code'].map(adjustments).fillna(0)
    top['final_score'] = top['total_score'] + top['deep_adj']
    top = top.sort_values('final_score', ascending=False)

    # Portfolio construction
    print("\n  Building portfolio...")
    invest_pct = (100 - cash_pct) / 100
    selected = []
    ind_count = {}
    for _, row in top.iterrows():
        ind = row.get('industry', 'Unknown')
        if ind_count.get(ind, 0) >= max_per_ind:
            continue
        selected.append(row)
        ind_count[ind] = ind_count.get(ind, 0) + 1
        if len(selected) >= portfolio_size:
            break

    if len(selected) < portfolio_size:
        for _, row in top.iterrows():
            if row['code'] not in [r['code'] for r in selected]:
                selected.append(row)
                if len(selected) >= portfolio_size:
                    break

    n = len(selected)
    weights = [1.0 / n * (1 + 0.02 * (n - i - 1)) for i in range(n)]
    tw = sum(weights)
    weights = [w / tw * invest_pct for w in weights]

    positions = []
    total_invested = 0
    for i, row in enumerate(selected):
        alloc = capital * weights[i]
        price = float(row['price'])
        shares = max(int(alloc / price / 100) * 100, 100)
        cost = shares * price
        total_invested += cost
        code = row['code']

        idx_tag = ("CSI300" if code in csi300 else
                   ("CSI500" if code in csi500 else
                    ("CSI1000" if code in csi1000 else "-")))

        score_detail = {
            'd1_industry': int(row['d1_industry']),
            'd2_moat': int(row['d2_moat']),
            'd3_financial': int(row['d3_financial']),
            'd4_governance': int(row['d4_governance']),
            'd5_return': int(row['d5_return']),
            'd6_valuation': int(row['d6_valuation']),
            'deep_adj': int(row.get('deep_adj', 0)),
        }

        risk_flags = []
        dd = details_map.get(code, {})
        if dd.get('ar_turnover_warning'): risk_flags.append("AR deterioration")
        if dd.get('inventory_warning'): risk_flags.append("Inventory piling")
        alr = dd.get('asset_liability_ratio')
        if alr and alr > 60: risk_flags.append(f"Debt {alr}%")
        if row.get('has_rev_cliff') == 1: risk_flags.append("Revenue volatile")

        pe = row.get('pe_est', np.nan)
        buy_note = "Build in 3 tranches"
        if pd.notna(pe) and pe > 25: buy_note = "Wait for pullback, currently expensive"
        elif pd.notna(pe) and pe < 10: buy_note = "Attractive valuation, can start first tranche"

        positions.append({
            'rank': i + 1,
            'code': code,
            'name': str(row['name']),
            'industry': str(row.get('industry', '')),
            'price': round(price, 2),
            'pe_est': round(float(pe), 1) if pd.notna(pe) else '-',
            'roe_avg': round(float(row.get('roe_avg', 0)), 1) if pd.notna(row.get('roe_avg')) else '-',
            'gross_margin': round(float(row.get('gross_margin_avg', 0)), 1) if pd.notna(row.get('gross_margin_avg')) else '-',
            'cf_ratio': round(float(row.get('cf_to_profit_ratio', 0)), 2) if pd.notna(row.get('cf_to_profit_ratio')) else '-',
            'rev_yoy': round(float(row.get('rev_yoy', 0)), 1) if pd.notna(row.get('rev_yoy')) else '-',
            'profit_yoy': round(float(row.get('profit_yoy', 0)), 1) if pd.notna(row.get('profit_yoy')) else '-',
            'index': idx_tag,
            'score_detail': score_detail,
            'total_score': int(row['total_score']),
            'final_score': int(row['final_score']),
            'risk_flags': risk_flags,
            'buy_note': buy_note,
            'deep_detail': dd,
            'weight': round(weights[i] * 100, 1),
            'shares': shares,
            'cost': round(cost, 0),
        })

    # Observation pool
    observe_rows = []
    for _, row in top.iterrows():
        if row['code'] not in [p['code'] for p in positions]:
            pe = row.get('pe_est', np.nan)
            observe_rows.append({
                'code': row['code'],
                'name': str(row['name']),
                'industry': str(row.get('industry', '')),
                'price': round(float(row['price']), 2),
                'pe_est': round(float(pe), 1) if pd.notna(pe) else '-',
                'roe_avg': round(float(row.get('roe_avg', 0)), 1) if pd.notna(row.get('roe_avg')) else '-',
                'total_score': int(row['total_score']),
                'final_score': int(row.get('final_score', row['total_score'])),
            })
            if len(observe_rows) >= 10:
                break

    return positions, observe_rows, total_invested


# ========================================================================
# MAIN
# ========================================================================

def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else None
    config = load_config(config_path)
    cfg = config.get('screening', {})
    capital = cfg.get('capital', 400000)

    TODAY = datetime.now().strftime('%Y%m%d')
    TODAY_DASH = datetime.now().strftime('%Y-%m-%d')

    print("=" * 100)
    print(f"  A-Stock Screener v5 -- Three-Layer System")
    print(f"  {TODAY_DASH} | Capital {capital/10000:.0f}W CNY")
    print("=" * 100)

    # Fetch data
    data = fetch_all_data()
    primary_key = data['primary_key']

    # Normalize
    norm_periods = {k: normalize_earnings(v) for k, v in data['earnings_periods'].items()}
    primary = norm_periods[primary_key].copy()
    data['primary_key'] = primary_key  # Pass through

    # Feature engineering
    mf_df = build_multi_year_features(norm_periods, primary)

    # Layer 1: Hard filter
    filtered_df, initial_count, passed_count = hard_filter(primary, mf_df, data, config)

    # Layer 2: Scoring
    scored_df, tier_counts = score_all(filtered_df, data, config)

    # Layer 3: Deep analysis + portfolio
    positions, observe_rows, total_invested = deep_analyze_and_build(scored_df, data, config)

    # Console output
    cash = capital - total_invested
    print("\n" + "=" * 120)
    print(f"  Core Pool -- Recommended Portfolio (Top {len(positions)})")
    print("=" * 120)

    header = f"{'#':<3} {'Code':<8} {'Name':<10} {'Industry':<12} {'Price':>7} {'PE':>6} {'ROE%':>6} {'GM%':>6} {'CF':>6} {'Total':>5} {'Final':>5} {'Wt%':>6} {'Cost':>9}"
    print(header)
    print("-" * 120)

    for p in positions:
        roe_s = f"{p['roe_avg']:>6}" if isinstance(p['roe_avg'], (int, float)) else f"{p['roe_avg']:>6}"
        gm_s = f"{p['gross_margin']:>6}" if isinstance(p['gross_margin'], (int, float)) else f"{p['gross_margin']:>6}"
        cf_s = f"{p['cf_ratio']:>6}" if isinstance(p['cf_ratio'], (int, float)) else f"{p['cf_ratio']:>6}"
        pe_s = f"{p['pe_est']:>6}" if isinstance(p['pe_est'], (int, float)) else f"{p['pe_est']:>6}"
        print(f"{p['rank']:<3} {p['code']:<8} {p['name']:<10} {p['industry']:<12} {p['price']:>7.2f} {pe_s} {roe_s} {gm_s} {cf_s} {p['total_score']:>5} {p['final_score']:>5} {p['weight']:>6.1f} {p['cost']:>9,.0f}")

    print("-" * 120)
    print(f"  Invested: {total_invested:,.0f} | Cash: {cash:,.0f} | Position: {total_invested/capital*100:.1f}%")

    # Buy discipline
    print("\n" + "=" * 100)
    print("  Buy Discipline")
    print("=" * 100)
    print("""
  1. Don't go heavy when the narrative is hottest
  2. Build in 3 tranches: entry -> confirmation -> dislocation
  3. Write sell conditions BEFORE buying:
     - Core product growth below expectations 2 consecutive quarters
     - Gross margin deterioration without explanation
     - AR / inventory significantly worsening
     - Major management behavior deviation
     - Industry competitive structure broken
  4. Stop-loss: -8% per stock
  5. Position: max 15% per stock, min 9% cash
""")

    # Save results
    results = {
        'run_date': TODAY_DASH,
        'version': 'v5',
        'capital': capital,
        'methodology': 'Three layers: Hard Filter -> 100-Point Six-Dimension Scoring -> Buy Discipline',
        'total_scanned': initial_count,
        'after_hard_filter': passed_count,
        'scoring_model': {
            'D1_Industry_Track': '20pts (index + industry type + growth)',
            'D2_Competitive_Moat': '20pts (margin + ROE consistency + scale)',
            'D3_Financial_Quality': '25pts (ROE + CF matching + margins + stability)',
            'D4_Management_Governance': '15pts (pledge + dividends + index proxy)',
            'D5_Shareholder_Returns': '10pts (yield + payout + CF coverage)',
            'D6_Valuation_Gap': '10pts (PE vs fair PE + momentum)',
            'deep_adjustment': 'Per-stock +-5 pts from deep indicators',
        },
        'tier_classification': tier_counts,
        'total_invested': total_invested,
        'cash_reserve': cash,
        'portfolio': positions,
        'observation_pool': observe_rows,
        'buy_discipline': {
            'rule_1': "Don't go heavy when narrative is hottest",
            'rule_2': 'Build in 3 tranches: entry -> confirmation -> dislocation',
            'rule_3': 'Write sell conditions BEFORE buying',
            'sell_triggers': [
                'Core product growth below expectations 2 consecutive quarters',
                'Gross margin deterioration without explanation',
                'AR / inventory significantly worsening',
                'Major management behavior deviation',
                'Industry competitive structure broken'
            ]
        }
    }

    # Output
    out_cfg = config.get('output', {})
    out_dir = Path(__file__).parent.parent / out_cfg.get('output_dir', 'output')
    out_dir.mkdir(parents=True, exist_ok=True)

    if out_cfg.get('save_json', True):
        json_path = out_dir / 'screener_results.json'
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"\n  Results saved: {json_path}")

    print("\n  [!] Disclaimer: This is a quantitative screening tool, not investment advice.")
    print("      Invest with caution. Combine with industry research and deep analysis.")

    return results


if __name__ == "__main__":
    main()
