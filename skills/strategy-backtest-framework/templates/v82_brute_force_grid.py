#!/usr/bin/env python3
"""V8.2 暴力参数搜索模板
两阶段架构: Phase1预计算评分 → Phase2遍历参数组合
10秒跑完9000+组合（7392个有效），无需重复扫描股票池

参数搜索空间:
  - 评分区间: 多档(60-70, 70-80, 75-85, 80-90, 85-95, 90-100, 宽区间等)
  - 止损: -5%, -8%, -10%, -12%, -15%, -20%
  - 止盈激活: +3%, +5%, +8%, +10%, +12%, +15%, +20%
  - 回落幅度: 0.5%, 1%, 2%, 3%, 5%
  - TOP N: 3, 4, 5, 8

核心优化: Phase1缓存所有评分+未来K线, Phase2只做交易模拟(O(1)查找)
"""
import json, os, sys, time
from datetime import datetime
from itertools import product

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
MAX_HOLD_DAYS = 20

# ─── K-line cache ───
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

def get_future_klines(code, start_date):
    kl = load_all_klines(code)
    if not kl:
        return []
    return [k for k in kl if k['date'] >= start_date][:MAX_HOLD_DAYS + 5]

# ─── Scoring (V8.2) ───
def score_stock(kl, amp):
    """复制buy_scanner的V8.2评分逻辑"""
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
    if VOL_SWEET_LOW <= amp <= VOL_SWEET_HIGH:
        signal_score += 10
    elif amp > VOL_SWEET_HIGH:
        signal_score += 5
    if kdj_cross and j_val < 80:
        signal_score += 20
    if above_ma60:
        signal_score += 15
    if vol_ratio >= VOL_RATIO_MIN:
        signal_score += 10
    if vol_break:
        signal_score += 25

    if rsi < 30:
        signal_score += RSI_OVERSOLD_BONUS
    elif 50 <= rsi < 60:
        signal_score += RSI_MOMENTUM_BONUS
    elif 40 <= rsi < 50:
        signal_score -= RSI_BLIND_PENALTY
    elif rsi > 65:
        signal_score -= RSI_OVERBOUGHT_PENALTY

    if 2.0 <= vol_ratio <= 2.5:
        signal_score += VOL_RATIO_SWEET_BONUS
    elif vol_ratio > 2.5:
        signal_score -= VOL_RATIO_DISTRIB_PENALTY

    if signal_score >= 50 and kdj_cross and above_ma60 and vol_break:
        grade = 3
    elif signal_score >= 35 and kdj_cross and above_ma60:
        grade = 2
    elif signal_score >= 20 and kdj_cross:
        grade = 1
    else:
        return None

    return {
        'price': price, 'score': signal_score, 'grade': grade,
        'rsi': round(rsi, 1), 'vol_ratio': round(vol_ratio, 2),
    }

def simulate_trade(future_klines, entry_price, stop_loss, trail_activate, trail_drop):
    """交易模拟: 止损+移动止盈+到期清仓"""
    if not future_klines:
        return None
    peak = entry_price
    trailing_active = False
    sl_price = entry_price * (1 + stop_loss)
    for i, k in enumerate(future_klines):
        if i >= MAX_HOLD_DAYS:
            return (future_klines[i-1]['close'] - entry_price) / entry_price * 100
        high, low, close = k['high'], k['low'], k['close']
        if high > peak:
            peak = high
        if not trailing_active and peak >= entry_price * (1 + trail_activate):
            trailing_active = True
        if trailing_active:
            trailing_price = peak * (1 - trail_drop)
            if low <= trailing_price:
                return (trailing_price - entry_price) / entry_price * 100
        if low <= sl_price:
            return stop_loss * 100
    return (future_klines[-1]['close'] - entry_price) / entry_price * 100


def main():
    t0 = time.time()

    # ─── 配置回测区间 ───
    with open(os.path.join(KLINE_DIR, '000001.json')) as f:
        ref = json.load(f)
    all_dates = [k['date'] for k in ref['klines']]
    # 修改这两行调整回测区间
    start_idx = all_dates.index('2026-05-06')
    end_idx = all_dates.index('2026-06-05')
    pick_dates = all_dates[start_idx:end_idx]
    verify_dates = all_dates[start_idx+1:end_idx+1]

    # 候选池
    with open(VOL_FILE) as f:
        vol_data = json.load(f)
    high = vol_data.get('high_volatility', {})
    mid = vol_data.get('mid_volatility', {})
    mid_plus = {c: v for c, v in mid.items() if v.get('avg_amp', 0) >= 0.05}
    candidates_pool = {**high, **mid_plus}

    print(f"📅 暴力参数搜索: {pick_dates[0]} ~ {verify_dates[-1]} ({len(pick_dates)}天)")

    # ═══════ Phase 1: 预计算 ═══════
    all_daily_scores = {}
    future_cache = {}
    for t_minus1, t_day in zip(pick_dates, verify_dates):
        scored = []
        for code, info in candidates_pool.items():
            name = info.get('name', code)
            amp = info.get('avg_amp', 0)
            kl = load_kline_sliced(code, t_minus1)
            if not kl:
                continue
            result = score_stock(kl, amp)
            if result:
                result['code'] = code
                result['name'] = name
                scored.append(result)
        scored.sort(key=lambda x: -x['score'])
        all_daily_scores[t_day] = scored
        for s in scored:
            key = (s['code'], t_day)
            if key not in future_cache:
                future_cache[key] = get_future_klines(s['code'], t_day)

    print(f"   Phase 1: {time.time()-t0:.0f}s")

    # ═══════ Phase 2: Grid Search ═══════
    score_ranges = [
        (60,70),(70,80),(75,85),(80,90),(85,95),(90,100),
        (60,80),(70,90),(80,100),(60,100),(70,100),
    ]
    stop_losses = [-0.05,-0.08,-0.10,-0.12,-0.15,-0.20]
    trail_activates = [0.03,0.05,0.08,0.10,0.12,0.15,0.20]
    trail_drops = [0.005,0.01,0.02,0.03,0.05]
    top_ns = [3,4,5,8]

    all_results = []
    for (sr_lo, sr_hi), sl, ta, td, top_n in product(
        score_ranges, stop_losses, trail_activates, trail_drops, top_ns
    ):
        if ta <= td * 2:
            continue
        trades = []
        for t_day in verify_dates:
            scored = all_daily_scores.get(t_day, [])
            picks = [s for s in scored if sr_lo <= s['score'] < sr_hi][:top_n]
            for s in picks:
                future = future_cache.get((s['code'], t_day), [])
                if not future:
                    continue
                entry = future[0]['open']
                ret = simulate_trade(future, entry, sl, ta, td)
                if ret is not None:
                    trades.append(ret)
        if len(trades) < 10:
            continue
        wins = sum(1 for r in trades if r > 0)
        win_rets = [r for r in trades if r > 0]
        loss_rets = [r for r in trades if r <= 0]
        avg_win = sum(win_rets)/len(win_rets) if win_rets else 0
        avg_loss = sum(loss_rets)/len(loss_rets) if loss_rets else 0
        all_results.append({
            'score_range': f'{sr_lo}-{sr_hi}', 'sr_lo': sr_lo, 'sr_hi': sr_hi,
            'stop_loss': sl, 'trail_act': ta, 'trail_drop': td, 'top_n': top_n,
            'trades': len(trades), 'wins': wins,
            'win_rate': wins/len(trades)*100,
            'avg_ret': sum(trades)/len(trades),
            'total_ret': sum(trades),
            'profit_factor': abs(sum(win_rets)/sum(loss_rets)) if loss_rets and sum(loss_rets)!=0 else 999,
        })

    # ═══════ Output ═══════
    all_results.sort(key=lambda x: -x['avg_ret'])
    print(f"\n{'='*90}")
    print(f"🏆 TOP 30 (按平均收益)")
    print(f"{'='*90}")
    print(f"{'排名':>3} {'评分':>7} {'止损':>5} {'激活':>5} {'回落':>5} {'TOP':>3} {'交易':>4} {'胜率':>5} {'均收':>7} {'累计':>8} {'PF':>6}")
    print(f"{'-'*90}")
    for i, r in enumerate(all_results[:30], 1):
        print(f"{i:>3} {r['score_range']:>7} {r['stop_loss']*100:>4.0f}% {r['trail_act']*100:>4.0f}% "
              f"{r['trail_drop']*100:>4.1f}% {r['top_n']:>3} {r['trades']:>4} {r['win_rate']:>4.0f}% "
              f"{r['avg_ret']:>+6.2f}% {r['total_ret']:>+7.1f}% {r['profit_factor']:>5.2f}")

    print(f"\n⏱ 总耗时: {time.time()-t0:.0f}s, {len(all_results)}个有效组合")

if __name__ == '__main__':
    main()
