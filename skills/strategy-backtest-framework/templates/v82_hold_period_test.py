#!/usr/bin/env python3
"""持仓周期对比测试模板
同一批选股 → 分别按2天/3天/4天持仓周期模拟
止盈止损策略不变,只改持仓天数

输出: 每日每只股票的分周期表现对照表
核心指标: 盈利因子(2天最优) vs 胜率(3天最优) vs 累计收益(4天最优)
"""
import json, os, sys

sys.path.insert(0, '~/oddindicators/scripts')
from buy_scanner import (
    calc_ma, calc_kdj, calc_rsi, calc_vol_ratio,
    detect_kdj_cross, detect_ma_break_with_volume,
    VOL_SWEET_LOW, VOL_SWEET_HIGH,
    MA_TREND, MA_BREAK,
    VOL_RATIO_MIN, VOL_RATIO_HARD_MIN,
    RSI_OVERSOLD_BONUS, RSI_MOMENTUM_BONUS, RSI_BLIND_PENALTY,
    RSI_OVERBOUGHT_PENALTY, VOL_RATIO_SWEET_BONUS,
    VOL_RATIO_DISTRIB_PENALTY,
)

BASE_DIR = '~/oddindicators'
KLINE_DIR = os.path.join(BASE_DIR, 'data', 'klines_cache')
VOL_FILE = os.path.join(BASE_DIR, 'data', 'stock_volatility_tiers.json')

# ─── 参数配置 ───
SCORE_MIN = 80
SCORE_MAX = 90
TOP_N = 3
STOP_LOSS = -0.12
TRAIL_ACTIVATE = 0.15
TRAIL_DROP = 0.005
HOLD_PERIODS = [2, 3, 4]  # 要对比的持仓周期

# ─── K-line ───
_kline_cache = {}
def load_all_klines(code):
    if code not in _kline_cache:
        p = os.path.join(KLINE_DIR, f'{code}.json')
        if os.path.exists(p):
            with open(p) as f:
                data = json.load(f)
            _kline_cache[code] = data.get('klines', data) if isinstance(data, dict) else data
        else:
            _kline_cache[code] = None
    return _kline_cache[code]

def load_kline_sliced(code, end_date):
    kl = load_all_klines(code)
    if not kl:
        return None
    sliced = [k for k in kl if k['date'] <= end_date]
    return sliced if len(sliced) >= 60 else None

def score_stock(kl, amp):
    """V8.2评分逻辑"""
    if not kl or len(kl) < 60:
        return None
    idx = len(kl) - 1
    price = kl[idx]['close']
    closes = [k['close'] for k in kl]
    ma60 = calc_ma(closes, MA_TREND)
    above_ma60 = ma60 is not None and price > ma60
    kdj_cross, _ = detect_kdj_cross(kl)
    _, _, j_val = calc_kdj(kl, idx)
    vol_ratio = calc_vol_ratio(kl, idx)
    rsi = calc_rsi(kl, idx)
    vol_break = detect_ma_break_with_volume(kl)
    if vol_ratio < VOL_RATIO_HARD_MIN:
        return None
    signal_score = 0
    if VOL_SWEET_LOW <= amp <= VOL_SWEET_HIGH: signal_score += 10
    elif amp > VOL_SWEET_HIGH: signal_score += 5
    if kdj_cross and j_val < 80: signal_score += 20
    if above_ma60: signal_score += 15
    if vol_ratio >= VOL_RATIO_MIN: signal_score += 10
    if vol_break: signal_score += 25
    if rsi < 30: signal_score += RSI_OVERSOLD_BONUS
    elif 50 <= rsi < 60: signal_score += RSI_MOMENTUM_BONUS
    elif 40 <= rsi < 50: signal_score -= RSI_BLIND_PENALTY
    elif rsi > 65: signal_score -= RSI_OVERBOUGHT_PENALTY
    if 2.0 <= vol_ratio <= 2.5: signal_score += VOL_RATIO_SWEET_BONUS
    elif vol_ratio > 2.5: signal_score -= VOL_RATIO_DISTRIB_PENALTY
    if signal_score >= 50 and kdj_cross and above_ma60 and vol_break: grade = '★★★'
    elif signal_score >= 35 and kdj_cross and above_ma60: grade = '★★'
    elif signal_score >= 20 and kdj_cross: grade = '★'
    else: return None
    return {'price': price, 'score': signal_score, 'grade': grade,
            'rsi': round(rsi,1), 'vol_ratio': round(vol_ratio,2)}

def simulate_trade(future_klines, entry_price, max_hold):
    """交易模拟 with time exit"""
    if not future_klines: return None
    peak = entry_price
    trailing_active = False
    sl_price = entry_price * (1 + STOP_LOSS)
    for i, k in enumerate(future_klines):
        if i >= max_hold:
            return (future_klines[i-1]['close'] - entry_price) / entry_price * 100
        high, low, close = k['high'], k['low'], k['close']
        if high > peak: peak = high
        if not trailing_active and peak >= entry_price * (1 + TRAIL_ACTIVATE):
            trailing_active = True
        if trailing_active:
            trailing_price = peak * (1 - TRAIL_DROP)
            if low <= trailing_price:
                return (trailing_price - entry_price) / entry_price * 100
        if low <= sl_price:
            return STOP_LOSS * 100
        if i == max_hold - 1:
            return (close - entry_price) / entry_price * 100
    return (future_klines[-1]['close'] - entry_price) / entry_price * 100

def main():
    # ─── 修改这里的交易日 ───
    TRADE_DAYS = [
        ('2026-06-01', '2026-05-29'),
        ('2026-06-02', '2026-06-01'),
        ('2026-06-03', '2026-06-02'),
        ('2026-06-04', '2026-06-03'),
        ('2026-06-05', '2026-06-04'),
    ]

    with open(VOL_FILE) as f:
        vol_data = json.load(f)
    high = vol_data.get('high_volatility', {})
    mid = vol_data.get('mid_volatility', {})
    candidates_pool = {**high, **{c:v for c,v in mid.items() if v.get('avg_amp',0)>=0.05}}

    # 选股
    daily_picks = {}
    for trade_day, pick_day in TRADE_DAYS:
        picks = []
        for code, info in candidates_pool.items():
            kl = load_kline_sliced(code, pick_day)
            if not kl: continue
            result = score_stock(kl, info.get('avg_amp', 0))
            if result and SCORE_MIN <= result['score'] < SCORE_MAX:
                result['code'] = code
                result['name'] = info.get('name', code)
                picks.append(result)
        picks.sort(key=lambda x: -x['score'])
        daily_picks[trade_day] = picks[:TOP_N]

    # 分周期模拟
    period_results = {}
    for max_hold in HOLD_PERIODS:
        period_results[max_hold] = []
        for trade_day, _ in TRADE_DAYS:
            for s in daily_picks.get(trade_day, []):
                kl = load_all_klines(s['code'])
                if not kl: continue
                future = [k for k in kl if k['date'] >= trade_day][:max_hold+2]
                if not future: continue
                entry = future[0]['open']
                ret = simulate_trade(future, entry, max_hold)
                if ret is not None:
                    period_results[max_hold].append({
                        **s, 'trade_day': trade_day, 'entry': entry, 'return_pct': ret
                    })

    # 汇总
    print(f"{'='*80}")
    print(f"📈 持仓周期对比")
    print(f"{'='*80}")
    print(f"{'持仓':>4} {'交易':>4} {'盈利':>4} {'胜率':>5} {'均收':>7} {'累计':>8} {'PF':>6}")
    print(f"{'-'*80}")
    for mh in HOLD_PERIODS:
        trades = period_results[mh]
        if not trades: continue
        rets = [t['return_pct'] for t in trades]
        wins = [r for r in rets if r > 0]
        losses = [r for r in rets if r <= 0]
        wr = len(wins)/len(rets)*100
        pf = abs(sum(wins)/sum(losses)) if losses and sum(losses)!=0 else 999
        print(f"{mh:>3}天 {len(trades):>4} {len(wins):>4} {wr:>4.0f}% "
              f"{sum(rets)/len(rets):>+6.2f}% {sum(rets):>+7.1f}% {pf:>5.2f}")

if __name__ == '__main__':
    main()
