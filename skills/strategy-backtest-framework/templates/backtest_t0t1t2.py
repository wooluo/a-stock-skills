#!/usr/bin/env python3
"""
三层策略联合回测引擎 (T0 + T1 + T2)
=====================================
T0: ETF波动率轮动 (沪深300 vs 现金, MA50/vol20/lb252 — 注:生产应换MA2/vol40/lb280)
T1: 周成交量增长率选股 (2天短持, 10%止盈/1%回落/-10%止损)
T2: V8.3-FINAL 大盘趋势+量化选股 (4%止盈/1%回落/-12%止损)

回测规则:
  - 近6个月数据 (可修改START_DATE/END_DATE)
  - T+1 交易制度 (当日买入次日才能卖出)
  - 每个策略独立100K运行 + 加权组合视图
  - 大盘趋势过滤(T0/T2): 上证<MA5且<MA10 → 空仓

用法:
  python3 backtest_t0t1t2.py

数据依赖:
  ~/oddindicators/data/klines_cache/{code}.json     — 5296只日K线
  ~/oddindicators/data/fundamentals_cache/{code}.json — 基本面
  ~/oddindicators/data/stock_volatility_tiers.json    — 波动率分层

输出: 逐笔交易记录 + 收益统计 + 回撤分析 + 组合视图
"""

import json, os, glob, math, time
from datetime import datetime

# ======================== 路径配置 ========================
BASE_DIR = os.path.expanduser('~/oddindicators')
KLINE_DIR = os.path.join(BASE_DIR, 'data', 'klines_cache')
FUND_DIR  = os.path.join(BASE_DIR, 'data', 'fundamentals_cache')
VOL_FILE  = os.path.join(BASE_DIR, 'data', 'stock_volatility_tiers.json')

# ======================== 回测参数 ========================
START_DATE = '2025-12-08'   # 近6个月起点
END_DATE   = '2026-06-05'   # 最新数据
INITIAL_CAPITAL = 100_000

# --- T0 参数 ---
T0_MA_PERIOD    = 50
T0_VOL_WINDOW   = 20
T0_VOL_LOOKBACK = 252

# --- T1 参数 ---
T1_MAX_HOLD       = 2
T1_MAX_BUY_PER_DAY = 1
T1_TP_TRIGGER     = 0.10
T1_TRAILING       = 0.01
T1_SL             = -0.10
T1_MAX_HOLD_DAYS  = 2

# --- T2 参数 ---
T2_TP_TRIGGER     = 0.04
T2_TRAILING       = 0.01
T2_SL             = -0.12
T2_MAX_HOLD_DAYS  = 20
T2_SCORE_MIN      = 80
T2_SCORE_MAX      = 89
T2_MAX_POSITIONS  = 1

# ======================== 数据加载 ========================
def load_klines(code):
    path = os.path.join(KLINE_DIR, f'{code}.json')
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, list) else data.get('klines', [])
    except:
        return None

def load_klines_batch(codes):
    result = {}
    for code in codes:
        kl = load_klines(code)
        if kl and len(kl) >= 30:
            result[code] = kl
    return result

def load_fundamentals():
    funds, names = {}, {}
    for fp in glob.glob(os.path.join(FUND_DIR, '*.json')):
        try:
            with open(fp) as f:
                d = json.load(f)
            code = d.get('code', '')
            if code:
                funds[code] = d
                names[code] = d.get('name', '')
        except:
            pass
    return funds, names

def get_trade_dates(klines_map, start, end):
    dates = set()
    for klines in klines_map.values():
        for k in klines:
            if start <= k['date'] <= end:
                dates.add(k['date'])
    return sorted(dates)

# ======================== 技术指标 ========================
def calc_ma(closes, period):
    if len(closes) < period:
        return None
    return sum(closes[-period:]) / period

def calc_volatility(klines, window=20):
    if len(klines) < window + 1:
        return None
    closes = [k['close'] for k in klines[-(window+1):]]
    returns = [(closes[i] - closes[i-1]) / closes[i-1] for i in range(1, len(closes))]
    mean_r = sum(returns) / len(returns)
    var = sum((r - mean_r) ** 2 for r in returns) / len(returns)
    return math.sqrt(var * 252)

def calc_kdj(klines, idx, period=9):
    if idx < period:
        return (50, 50, 50)
    K, D = 50.0, 50.0
    for j in range(max(0, idx - period * 3), idx + 1):
        start = max(0, j - period + 1)
        highs = [klines[k]['high'] for k in range(start, j + 1)]
        lows  = [klines[k]['low'] for k in range(start, j + 1)]
        hh, ll = max(highs), min(lows)
        c = klines[j]['close']
        rsv = (c - ll) / (hh - ll) * 100 if hh != ll else 50
        K = 2/3 * K + 1/3 * rsv
        D = 2/3 * D + 1/3 * K
    J = 3 * K - 2 * D
    return (K, D, J)

def calc_rsi(klines, idx, period=14):
    if idx < period + 1:
        return 50
    gains, losses = [], []
    for j in range(idx - period, idx):
        diff = klines[j]['close'] - klines[j-1]['close']
        gains.append(max(0, diff))
        losses.append(max(0, -diff))
    avg_g = sum(gains) / period
    avg_l = sum(losses) / period
    return 100 if avg_l == 0 else 100 - 100 / (1 + avg_g / avg_l)

def calc_vol_ratio(klines, idx):
    if idx < 6:
        return 0
    vol_today = klines[idx].get('volume', 0)
    avg_vol = sum(klines[k].get('volume', 0) for k in range(idx - 5, idx)) / 5
    return vol_today / avg_vol if avg_vol > 0 else 0

def detect_kdj_cross(klines, idx, window=5):
    for j in range(max(1, idx - window + 1), idx + 1):
        k, d, _ = calc_kdj(klines, j)
        pk, pd, _ = calc_kdj(klines, j - 1)
        if pk <= pd and k > d:
            return True
    return False

def detect_ma_break_volume(klines, idx, ma_period=20):
    if idx < ma_period + 5:
        return False
    for j in range(max(ma_period, idx - 4), idx + 1):
        closes = [klines[k]['close'] for k in range(j - ma_period + 1, j + 1)]
        ma_val = sum(closes) / ma_period
        if klines[j-1]['close'] <= ma_val and klines[j]['close'] > ma_val:
            cur_vol = klines[j].get('volume', 0)
            avg_vol = sum(klines[k].get('volume', 0) for k in range(max(0, j-5), j)) / min(5, j)
            if avg_vol > 0 and cur_vol > avg_vol * 1.5:
                return True
    return False

# ======================== T0: ETF波动率轮动 ========================
def run_t0(all_dates, sh300_klines):
    capital = INITIAL_CAPITAL
    position = 0.0
    entry_price = 0.0
    daily_values = []
    trades = []
    date_idx = {k['date']: i for i, k in enumerate(sh300_klines)}
    in_position = False

    for di, date in enumerate(all_dates):
        idx = date_idx.get(date)
        if idx is None or idx < T0_VOL_LOOKBACK + T0_MA_PERIOD:
            val = position * sh300_klines[-1]['close'] if in_position else capital
            daily_values.append({'date': date, 'value': val, 'action': 'N/A'})
            continue

        today_kl = sh300_klines[:idx+1]
        close = today_kl[-1]['close']
        closes = [k['close'] for k in today_kl]
        ma = calc_ma(closes, T0_MA_PERIOD)
        vol20 = calc_volatility(today_kl, T0_VOL_WINDOW)

        # 1年波动率均值
        vol_history = []
        for v in range(T0_VOL_LOOKBACK):
            vi = idx - T0_VOL_LOOKBACK + v
            if vi >= T0_VOL_WINDOW:
                chunk = sh300_klines[:vi+1]
                v_ret = [(chunk[r]['close'] - chunk[r-1]['close']) / chunk[r-1]['close']
                         for r in range(len(chunk) - T0_VOL_WINDOW, len(chunk)) if r > 0]
                if v_ret:
                    m = sum(v_ret) / len(v_ret)
                    va = sum((r - m)**2 for r in v_ret) / len(v_ret)
                    vol_history.append(math.sqrt(va * 252))
        avg_vol = sum(vol_history) / len(vol_history) if vol_history else 0.3

        signal = ma is not None and close > ma and vol20 is not None and vol20 < avg_vol

        if signal and not in_position and di + 1 < len(all_dates):
            next_idx = date_idx.get(all_dates[di + 1])
            if next_idx is not None:
                buy_price = sh300_klines[next_idx]['open']
                position = capital / buy_price
                entry_price = buy_price
                capital = 0
                in_position = True
                trades.append({'date': all_dates[di+1], 'action': 'BUY', 'price': buy_price})
        elif not signal and in_position:
            sell_price = close
            capital = position * sell_price
            pnl = (sell_price - entry_price) / entry_price * 100
            trades.append({'date': date, 'action': 'SELL', 'price': sell_price, 'pnl_pct': round(pnl, 2)})
            position = 0
            in_position = False

        val = position * close if in_position else capital
        daily_values.append({'date': date, 'value': round(val, 2)})

    if in_position:
        last = sh300_klines[-1]['close']
        capital = position * last
        trades.append({'date': all_dates[-1], 'action': 'SELL', 'price': last,
                       'pnl_pct': round((last - entry_price) / entry_price * 100, 2)})

    return {'strategy': 'T0-ETF轮动', 'final_capital': round(capital, 2),
            'daily_values': daily_values, 'trades': trades}

# ======================== T1: 周量增长选股 ========================
def screen_t1(date, klines_map, fundamentals, stock_names):
    candidates = []
    for code, klines in klines_map.items():
        if len(klines) < 30:
            continue
        idx = next((i for i, k in enumerate(klines) if k['date'] == date), None)
        if idx is None or idx < 25:
            continue
        name = stock_names.get(code, '')
        if 'ST' in name.upper():
            continue
        k = klines[idx]
        close, vol = k['close'], k.get('volume', 0)
        prev = klines[idx-1]['close'] if idx > 0 else None
        if not prev:
            continue
        chg = (close - prev) / prev * 100
        if chg <= 0 or chg >= 3.5:
            continue
        if idx >= 5 and (close - klines[idx-5]['close']) / klines[idx-5]['close'] * 100 >= 8:
            continue
        if idx >= 20 and (close - klines[idx-20]['close']) / klines[idx-20]['close'] * 100 >= 10:
            continue
        if close <= 3 or close > 20:
            continue
        avg5 = sum(klines[idx-i].get('volume', 0) for i in range(1, 6)) / 5
        if avg5 <= 0 or vol / avg5 <= 0.8:
            continue
        fund = fundamentals.get(code, {})
        tmv = fund.get('total_mv', 0)
        if tmv <= 0 or tmv >= 300:
            continue
        cmv = fund.get('circ_mv', tmv) or tmv
        shares = cmv * 1e8 / close
        turnover = vol / shares * 100 if shares > 0 else 0
        if turnover >= 15:
            continue
        if idx >= 10:
            tw = sum(klines[idx-i].get('volume', 0) for i in range(5)) / 5
            lw = sum(klines[idx-i].get('volume', 0) for i in range(5, 10)) / 5
            wvg = (tw / lw - 1) if lw > 0 else 0
        else:
            continue
        if wvg <= 0:
            continue
        candidates.append({'code': code, 'name': name, 'close': close, 'week_vol_growth': wvg})
    candidates.sort(key=lambda x: x['week_vol_growth'], reverse=True)
    return candidates

def run_t1(all_dates, klines_map, fundamentals, stock_names):
    capital = INITIAL_CAPITAL
    holdings = []
    trades = []
    daily_values = []
    pending = []

    for di, date in enumerate(all_dates):
        # T+1 买入
        if pending:
            for code, name in pending:
                kl = klines_map.get(code)
                if not kl:
                    continue
                idx = next((i for i, k in enumerate(kl) if k['date'] == date), None)
                if idx is None:
                    continue
                bp = kl[idx]['open']
                if capital < bp * 100:
                    continue
                sh = int(capital / bp / 100) * 100
                if sh == 0:
                    continue
                cost = sh * bp
                capital -= cost
                holdings.append({'code': code, 'name': name, 'shares': sh,
                    'buy_price': bp, 'hold_days': 0, 'high_since': kl[idx]['high'],
                    'cost': cost, 'can_sell': False})
                trades.append({'date': date, 'code': code, 'name': name,
                    'action': 'BUY', 'price': bp, 'shares': sh})
            pending = []

        # 检查持仓
        new_h = []
        for h in holdings:
            kl = klines_map.get(h['code'], [])
            tk = next((k for k in kl if k['date'] == date), None)
            if tk is None:
                h['hold_days'] += 1; h['can_sell'] = True; new_h.append(h); continue
            if not h['can_sell']:
                h['can_sell'] = True; h['hold_days'] += 1
                h['high_since'] = max(h['high_since'], tk['high'])
                new_h.append(h); continue
            if tk['high'] > h['high_since']:
                h['high_since'] = tk['high']
            pnl = (tk['close'] - h['buy_price']) / h['buy_price']
            sell = None; sp = tk['close']
            low_pnl = (tk['low'] - h['buy_price']) / h['buy_price']
            if low_pnl <= T1_SL:
                sell = f'止损({low_pnl*100:.1f}%)'; sp = h['buy_price'] * (1 + T1_SL)
            elif pnl >= T1_TP_TRIGGER or (h['high_since'] - h['buy_price']) / h['buy_price'] >= T1_TP_TRIGGER:
                dd = (h['high_since'] - tk['close']) / h['high_since'] if h['high_since'] > 0 else 0
                if dd >= T1_TRAILING:
                    sell = f'移动止盈(回撤{dd*100:.1f}%)'
            elif h['hold_days'] >= T1_MAX_HOLD_DAYS:
                sell = f'到期({h["hold_days"]}天)'
            h['hold_days'] += 1
            if sell:
                capital += h['shares'] * sp
                trades.append({'date': date, 'code': h['code'], 'name': h['name'],
                    'action': 'SELL', 'price': round(sp, 3), 'shares': h['shares'],
                    'reason': sell, 'pnl_pct': round((sp - h['buy_price']) / h['buy_price'] * 100, 2),
                    'profit': round(h['shares'] * sp - h['cost'], 2)})
            else:
                new_h.append(h)
        holdings = new_h

        # 选股
        if len(holdings) < T1_MAX_HOLD and len(pending) < T1_MAX_BUY_PER_DAY:
            cands = screen_t1(date, klines_map, fundamentals, stock_names)
            if cands:
                pending = [(cands[0]['code'], cands[0]['name'])]

        # 净值
        pv = capital
        for h in holdings:
            kl = klines_map.get(h['code'], [])
            tk = next((k for k in kl if k['date'] == date), None)
            if tk:
                pv += h['shares'] * tk['close']
        daily_values.append({'date': date, 'value': round(pv, 2)})

    # 清仓
    for h in holdings:
        kl = klines_map.get(h['code'], [])
        if kl:
            lc = kl[-1]['close']
            capital += h['shares'] * lc
            trades.append({'date': all_dates[-1], 'code': h['code'], 'name': h['name'],
                'action': 'SELL', 'price': lc, 'shares': h['shares'], 'reason': 'End',
                'pnl_pct': round((lc - h['buy_price']) / h['buy_price'] * 100, 2)})

    return {'strategy': 'T1-周量增长', 'final_capital': round(capital, 2),
            'daily_values': daily_values, 'trades': trades}

# ======================== T2: V8.3-FINAL ========================
def screen_t2(date, hv_codes, klines_map, sh_klines, sh_idx):
    best = None; best_score = 0
    for code, info in hv_codes.items():
        klines = klines_map.get(code)
        if not klines or len(klines) < 65:
            continue
        idx = next((i for i, k in enumerate(klines) if k['date'] == date), None)
        if idx is None or idx < 65:
            continue
        name = info.get('name', code)
        amp = info.get('avg_amp', 0)
        price = klines[idx]['close']
        closes = [k['close'] for k in klines[:idx+1]]
        ma60 = calc_ma(closes, 60)
        kdj_cross = detect_kdj_cross(klines, idx, 5)
        _, _, j_val = calc_kdj(klines, idx)
        vr = calc_vol_ratio(klines, idx)
        rsi = calc_rsi(klines, idx)
        vb = detect_ma_break_volume(klines, idx)
        if vr < 1.0:
            continue
        if idx >= 5 and (price - klines[idx-5]['close']) / klines[idx-5]['close'] > 0.15:
            continue
        if rsi > 70:
            continue
        score = 0
        if 0.05 <= amp <= 0.08: score += 10
        elif amp > 0.08: score += 5
        if kdj_cross and j_val < 80: score += 20
        if ma60 and price > ma60: score += 15
        if vr >= 1.0: score += 10
        if vb: score += 25
        if rsi < 30: score += 15
        elif 50 <= rsi < 60: score += 10
        elif 40 <= rsi < 50: score -= 5
        elif rsi > 65: score -= 10
        if 2.0 <= vr <= 2.5: score += 10
        elif vr > 2.5: score -= 10
        if T2_SCORE_MIN <= score <= T2_SCORE_MAX and score > best_score:
            best_score = score
            best = {'code': code, 'name': name, 'score': score, 'close': price}
    return best

def run_t2(all_dates, klines_map, sh_klines, vol_data):
    capital = INITIAL_CAPITAL
    holdings = []
    trades = []
    daily_values = []
    pending = None
    sh_di = {k['date']: i for i, k in enumerate(sh_klines)}
    hv = vol_data.get('high_volatility', {}) if vol_data else {}
    hv = {c: v for c, v in hv.items() if c in klines_map}

    for di, date in enumerate(all_dates):
        if pending:
            code, name = pending
            kl = klines_map.get(code)
            if kl:
                idx = next((i for i, k in enumerate(kl) if k['date'] == date), None)
                if idx is not None:
                    bp = kl[idx]['open']
                    if capital >= bp * 100:
                        sh = int(capital / bp / 100) * 100
                        if sh > 0:
                            capital -= sh * bp
                            holdings.append({'code': code, 'name': name, 'shares': sh,
                                'buy_price': bp, 'hold_days': 0,
                                'high_since': kl[idx]['high'], 'cost': sh * bp, 'can_sell': False})
                            trades.append({'date': date, 'code': code, 'name': name,
                                'action': 'BUY', 'price': bp, 'shares': sh})
            pending = None

        new_h = []
        for h in holdings:
            kl = klines_map.get(h['code'], [])
            tk = next((k for k in kl if k['date'] == date), None)
            if tk is None:
                h['hold_days'] += 1; h['can_sell'] = True; new_h.append(h); continue
            if not h['can_sell']:
                h['can_sell'] = True; h['hold_days'] += 1
                h['high_since'] = max(h['high_since'], tk['high'])
                new_h.append(h); continue
            if tk['high'] > h['high_since']:
                h['high_since'] = tk['high']
            pnl = (tk['close'] - h['buy_price']) / h['buy_price']
            sell = None; sp = tk['close']
            low_pnl = (tk['low'] - h['buy_price']) / h['buy_price']
            if low_pnl <= T2_SL:
                sell = f'止损({low_pnl*100:.1f}%)'; sp = h['buy_price'] * (1 + T2_SL)
            elif pnl >= T2_TP_TRIGGER or (h['high_since'] - h['buy_price']) / h['buy_price'] >= T2_TP_TRIGGER:
                dd = (h['high_since'] - tk['close']) / h['high_since'] if h['high_since'] > 0 else 0
                if dd >= T2_TRAILING:
                    sell = f'移动止盈(回撤{dd*100:.1f}%)'
            elif h['hold_days'] >= T2_MAX_HOLD_DAYS:
                sell = f'到期({h["hold_days"]}天)'
            h['hold_days'] += 1
            if sell:
                capital += h['shares'] * sp
                trades.append({'date': date, 'code': h['code'], 'name': h['name'],
                    'action': 'SELL', 'price': round(sp, 3), 'shares': h['shares'],
                    'reason': sell, 'pnl_pct': round((sp - h['buy_price']) / h['buy_price'] * 100, 2),
                    'profit': round(h['shares'] * sp - h['cost'], 2)})
            else:
                new_h.append(h)
        holdings = new_h

        # 大盘裁判
        si = sh_di.get(date)
        market_ok = True
        if si is not None and si >= 60:
            sc = [k['close'] for k in sh_klines[:si+1]]
            m5, m10 = calc_ma(sc, 5), calc_ma(sc, 10)
            if m5 and m10 and sc[-1] < m5 and sc[-1] < m10:
                market_ok = False

        if market_ok and not pending and len(holdings) < T2_MAX_POSITIONS:
            pick = screen_t2(date, hv, klines_map, sh_klines, si)
            if pick:
                pending = (pick['code'], pick['name'])

        pv = capital
        for h in holdings:
            kl = klines_map.get(h['code'], [])
            tk = next((k for k in kl if k['date'] == date), None)
            if tk:
                pv += h['shares'] * tk['close']
        daily_values.append({'date': date, 'value': round(pv, 2)})

    for h in holdings:
        kl = klines_map.get(h['code'], [])
        if kl:
            lc = kl[-1]['close']
            capital += h['shares'] * lc
            trades.append({'date': all_dates[-1], 'code': h['code'], 'name': h['name'],
                'action': 'SELL', 'price': lc, 'shares': h['shares'], 'reason': 'End',
                'pnl_pct': round((lc - h['buy_price']) / h['buy_price'] * 100, 2)})

    return {'strategy': 'T2-V8.3-FINAL', 'final_capital': round(capital, 2),
            'daily_values': daily_values, 'trades': trades}

# ======================== 统计分析 ========================
def analyze(result):
    dv = result['daily_values']
    trades = [t for t in result['trades'] if t['action'] == 'SELL' and 'pnl_pct' in t]
    if not dv:
        return None
    initial = INITIAL_CAPITAL
    final = result['final_capital']
    ret = (final - initial) / initial * 100
    peak = 0; max_dd = 0
    for d in dv:
        peak = max(peak, d['value'])
        dd = (peak - d['value']) / peak * 100 if peak > 0 else 0
        max_dd = max(max_dd, dd)
    n = len(trades)
    wins = [t for t in trades if t.get('pnl_pct', 0) > 0]
    losses = [t for t in trades if t.get('pnl_pct', 0) <= 0]
    wr = len(wins) / n * 100 if n > 0 else 0
    aw = sum(t['pnl_pct'] for t in wins) / len(wins) if wins else 0
    al = sum(t['pnl_pct'] for t in losses) / len(losses) if losses else 0
    at = sum(t['pnl_pct'] for t in trades) / n if n > 0 else 0
    gp = sum(t.get('profit', t['pnl_pct'] * INITIAL_CAPITAL / 100) for t in wins) if wins else 0
    gl = abs(sum(t.get('profit', t['pnl_pct'] * INITIAL_CAPITAL / 100) for t in losses)) if losses else 0
    pf = gp / gl if gl > 0 else float('inf')
    drs = [(dv[i]['value'] - dv[i-1]['value']) / dv[i-1]['value']
           for i in range(1, len(dv)) if dv[i-1]['value'] > 0]
    if drs:
        avg_dr = sum(drs) / len(drs)
        std_dr = math.sqrt(sum((r - avg_dr)**2 for r in drs) / len(drs))
        sharpe = avg_dr / std_dr * math.sqrt(252) if std_dr > 0 else 0
    else:
        sharpe = 0
    return {'strategy': result['strategy'], 'initial': initial, 'final': round(final, 2),
            'total_return_pct': round(ret, 2), 'max_drawdown_pct': round(max_dd, 2),
            'n_trades': n, 'win_rate': round(wr, 1), 'avg_win_pct': round(aw, 2),
            'avg_loss_pct': round(al, 2), 'avg_trade_pct': round(at, 2),
            'profit_factor': round(pf, 2) if pf != float('inf') else '∞',
            'sharpe': round(sharpe, 2), 'trading_days': len(dv)}

# ======================== 主函数 ========================
def main():
    print("=" * 70)
    print(f"  三层策略联合回测 (T0 + T1 + T2)")
    print(f"  区间: {START_DATE} ~ {END_DATE} | 本金: {INITIAL_CAPITAL:,} | T+1")
    print("=" * 70)

    sh_klines = load_klines('000001')
    sh300 = load_klines('000300')
    print(f"上证: {len(sh_klines)} bars | 沪深300: {len(sh300)} bars")

    vol_data = {}
    if os.path.exists(VOL_FILE):
        with open(VOL_FILE) as f:
            vol_data = json.load(f)

    funds, names = load_fundamentals()
    print(f"基本面: {len(funds)} 只")

    hv_codes = list(vol_data.get('high_volatility', {}).keys())
    hv_klines = load_klines_batch(hv_codes)
    print(f"高波动K线: {len(hv_klines)} 只")

    all_vol = hv_codes + list(vol_data.get('mid_volatility', {}).keys())
    t1_klines = load_klines_batch(all_vol)

    dates = get_trade_dates(hv_klines, START_DATE, END_DATE)
    sh_dates = set(k['date'] for k in sh_klines)
    dates = [d for d in dates if d in sh_dates]
    print(f"交易日: {len(dates)} ({dates[0]} ~ {dates[-1]})\n")

    results = {}
    for label, fn in [('T0', lambda: run_t0(dates, sh300)),
                       ('T1', lambda: run_t1(dates, t1_klines, funds, names)),
                       ('T2', lambda: run_t2(dates, hv_klines, sh_klines, vol_data))]:
        print(f"Running {label}...", end=' ')
        r = fn()
        results[label] = r
        print(f"¥{r['final_capital']:,.2f} ({len(r['trades'])} trades)")

    print(f"\n{'='*70}\n  结果汇总\n{'='*70}")
    print(f"{'指标':<16} {'T0':>14} {'T1':>14} {'T2':>14}")
    print("─" * 62)
    analyses = {k: analyze(results[k]) for k in ['T0', 'T1', 'T2']}
    for m, lb in [('total_return_pct','收益率%'),('max_drawdown_pct','回撤%'),
                  ('n_trades','笔数'),('win_rate','胜率%'),
                  ('avg_trade_pct','均收/笔%'),('profit_factor','盈利因子'),
                  ('sharpe','夏普')]:
        vals = []
        for k in ['T0','T1','T2']:
            v = analyses[k].get(m, 'N/A')
            vals.append(f'{v:>14,.2f}' if isinstance(v, float) else f'{str(v):>14}')
        print(f'{lb:<16} {vals[0]} {vals[1]} {vals[2]}')

    cf = sum(INITIAL_CAPITAL * w * (1 + analyses[k]['total_return_pct']/100)
             for k, w in [('T0', 0.4), ('T1', 0.35), ('T2', 0.25)])
    print(f"\n组合(40/35/25): ¥{cf:,.2f} ({(cf-INITIAL_CAPITAL)/INITIAL_CAPITAL*100:+.2f}%)")
    return results, analyses

if __name__ == '__main__':
    main()
