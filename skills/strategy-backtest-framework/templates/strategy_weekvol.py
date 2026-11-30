#!/usr/bin/env python3
"""
周成交量增长率策略 — 模板
=====================
选股: 非ST+上市>92天+5日涨<8%+20日涨<10%+换手<15%+价格3-20+当日涨0-3.5%+量比>0.8+市值<300亿+周量增>0
排序: 周成交量增长率从大到小
交易: 满仓2只,单日买1只,开盘买入,持股2天,10%启动移动止盈(回落1%),止损-10%

实测(2025-01~2026-06): +105.11%, 年化69.07%, 夏普1.41, 回撤36.35%, 胜率45.1%
"""

import json, os, glob, math
from collections import defaultdict

KLINE_DIR = '~/oddindicators/data/klines_cache'
FUND_DIR  = '~/oddindicators/data/fundamentals_cache'

START_DATE = '2025-01-01'
END_DATE   = '2026-06-04'
INITIAL_CAPITAL = 1_000_000
MAX_HOLD = 2
MAX_BUY_PER_DAY = 1
TAKE_PROFIT_TRIGGER = 0.10
TRAILING_STOP = 0.01
STOP_LOSS = -0.10
MAX_HOLD_DAYS = 2

def load_klines(code):
    path = f'{KLINE_DIR}/{code}.json'
    if not os.path.exists(path): return None
    with open(path) as f:
        data = json.load(f)
    return data if isinstance(data, list) else data.get('klines', [])

def load_fundamentals():
    funds = {}
    for fp in glob.glob(f'{FUND_DIR}/*.json'):
        with open(fp) as f:
            d = json.load(f)
        if d.get('code'): funds[d['code']] = d
    return funds

def build_date_index(klines_map):
    return {code: {k['date']: i for i, k in enumerate(klines)}
            for code, klines in klines_map.items()}

def calc_indicators(klines, idx):
    if idx < 25 or idx >= len(klines): return None
    k = klines[idx]
    close, vol = k['close'], k['volume']
    prev = klines[idx-1]['close']
    chg = (close - prev) / prev * 100
    chg5 = (close - klines[idx-5]['close']) / klines[idx-5]['close'] * 100
    chg20 = (close - klines[idx-20]['close']) / klines[idx-20]['close'] * 100
    avg_vol5 = sum(klines[idx-i]['volume'] for i in range(1,6)) / 5
    vol_ratio = vol / avg_vol5 if avg_vol5 > 0 else 0
    this_wk = sum(klines[idx-i]['volume'] for i in range(5)) / 5
    last_wk = sum(klines[idx-i]['volume'] for i in range(5,10)) / 5
    wk_growth = (this_wk / last_wk - 1) if last_wk > 0 else 0
    return {'date': k['date'], 'close': close, 'open': k['open'], 'high': k['high'],
            'low': k['low'], 'volume': vol, 'chg_pct': chg, 'chg5': chg5, 'chg20': chg20,
            'vol_ratio': vol_ratio, 'week_vol_growth': wk_growth, 'idx': idx}

def screen_stocks(date, klines_map, funds, names, date_idx):
    cands = []
    for code, klines in klines_map.items():
        if len(klines) < 92: continue
        name = names.get(code, '')
        if 'ST' in name.upper(): continue
        idx = date_idx.get(code, {}).get(date)
        if idx is None: continue
        ind = calc_indicators(klines, idx)
        if not ind: continue
        if ind['chg5'] >= 8 or ind['chg20'] >= 10: continue
        if ind['close'] <= 3 or ind['close'] > 20: continue
        if ind['chg_pct'] <= 0 or ind['chg_pct'] >= 3.5: continue
        if ind['vol_ratio'] <= 0.8: continue
        fund = funds.get(code, {})
        mv = fund.get('total_mv', 0)
        if mv <= 0 or mv >= 300: continue
        circ = fund.get('circ_mv', mv)
        if circ <= 0: continue
        shares = circ * 1e8 / ind['close']
        turnover = ind['volume'] / shares * 100
        if turnover >= 15: continue
        if ind['week_vol_growth'] <= 0: continue
        ind['code'] = code; ind['name'] = name; ind['turnover'] = turnover
        cands.append(ind)
    cands.sort(key=lambda x: x['week_vol_growth'], reverse=True)
    return cands

def backtest(klines_map, funds, names):
    date_idx = build_date_index(klines_map)
    dates = sorted({k['date'] for kl in klines_map.values() for k in kl
                    if START_DATE <= k['date'] <= END_DATE})
    cash = INITIAL_CAPITAL
    holdings, trades, daily_vals = [], [], []
    for di, date in enumerate(dates):
        # Sell check
        new_h = []
        for h in holdings:
            klines = klines_map.get(h['code'], [])
            ti = date_idx.get(h['code'], {}).get(date)
            if ti is None: new_h.append(h); continue
            tk = klines[ti]
            close, high = tk['close'], tk['high']
            if high > h['high']: h['high'] = high
            pnl = (close - h['buy_price']) / h['buy_price']
            sell, sp = None, close
            if pnl <= STOP_LOSS: sell = f"止损({pnl*100:.1f}%)"
            elif pnl >= TAKE_PROFIT_TRIGGER:
                peak = (h['high'] - h['buy_price']) / h['buy_price']
                pb = peak - pnl
                if pb >= TRAILING_STOP: sell = f"移动止盈(peak={h['high']},回撤{pb*100:.1f}%)"
            elif h['hold_days'] >= MAX_HOLD_DAYS: sell = f"到期({h['hold_days']}天)"
            h['hold_days'] += 1
            if sell:
                cash += h['shares'] * sp
                trades.append({'code': h['code'], 'name': h['name'], 'buy_date': h['buy_date'],
                    'buy_price': h['buy_price'], 'sell_date': date, 'sell_price': sp,
                    'shares': h['shares'], 'pnl_pct': (sp-h['buy_price'])/h['buy_price']*100,
                    'reason': sell})
            else: new_h.append(h)
        holdings = new_h
        # Buy
        slots = MAX_HOLD - len(holdings)
        if slots > 0:
            cands = screen_stocks(date, klines_map, funds, names, date_idx)
            held = {h['code'] for h in holdings}
            cands = [c for c in cands if c['code'] not in held]
            bought = 0
            for c in cands:
                if slots <= 0 or bought >= MAX_BUY_PER_DAY: break
                kl = klines_map[c['code']]
                ni = c['idx'] + 1
                if ni >= len(kl) or kl[ni]['open'] <= 0: continue
                bp = kl[ni]['open']
                bc = cash / slots
                sh = int(bc / bp / 100) * 100
                if sh < 100: continue
                cost = sh * bp
                if cost > cash: sh = int(cash/bp/100)*100; cost = sh*bp
                if sh < 100: continue
                cash -= cost
                holdings.append({'code': c['code'], 'name': c['name'], 'shares': sh,
                    'buy_price': bp, 'buy_date': kl[ni]['date'], 'high': kl[ni]['high'],
                    'hold_days': 0, 'today_close': kl[ni]['close']})
                slots -= 1; bought += 1
        # Net value
        for h in holdings:
            ti = date_idx.get(h['code'], {}).get(date)
            if ti is not None: h['today_close'] = klines_map[h['code']][ti]['close']
        mv = sum(h['shares'] * h['today_close'] for h in holdings)
        daily_vals.append({'date': date, 'total': cash + mv})
    return trades, daily_vals

def report(trades, dv):
    # See full version in strategy_weekvol.py
    init = INITIAL_CAPITAL
    final = dv[-1]['total']
    ret = (final - init) / init * 100
    yrs = len(dv) / 250
    ann = ((final/init)**(1/yrs)-1)*100
    peak = max_dd = 0
    for d in dv:
        if d['total'] > peak: peak = d['total']
        dd = (peak - d['total']) / peak
        max_dd = max(max_dd, dd)
    n = len(trades)
    wins = [t for t in trades if t['pnl_pct'] > 0]
    losses = [t for t in trades if t['pnl_pct'] <= 0]
    wr = len(wins)/n*100 if n else 0
    aw = sum(t['pnl_pct'] for t in wins)/len(wins) if wins else 0
    al = sum(t['pnl_pct'] for t in losses)/len(losses) if losses else 0
    print(f"总收益:{ret:+.2f}% 年化:{ann:+.2f}% 回撤:{max_dd*100:.2f}%")
    print(f"交易:{n}笔 胜率:{wr:.1f}% 盈亏比:{abs(aw/al):.2f}" if al else f"交易:{n}笔 胜率:{wr:.1f}%")

def main():
    print("加载数据...")
    funds = load_fundamentals()
    names = {c: d.get('name','') for c, d in funds.items()}
    klines_map = {}
    for code in funds:
        kl = load_klines(code)
        if kl and len(kl) > 60: klines_map[code] = kl
    print(f"  K线: {len(klines_map)} 只")
    print(f"回测 {START_DATE} ~ {END_DATE}...")
    trades, dv = backtest(klines_map, funds, names)
    report(trades, dv)

if __name__ == '__main__':
    main()
