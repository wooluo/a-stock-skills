#!/usr/bin/env python3
"""V8.2 月度回测模板：T-1收盘选股 → T日开盘买→收盘卖验证
用法: cd ~/oddindicators/scripts && PYTHONPATH=. python3 -u this_script.py
修改 PICK_START / PICK_END 控制回测区间。
"""
import json, os, sys
from datetime import datetime, timedelta

sys.path.insert(0, '~/oddindicators/scripts')
from buy_scanner import (
    calc_ma, calc_kdj, calc_rsi, calc_vol_ratio,
    detect_kdj_cross, detect_ma_break_with_volume,
    VOL_SWEET_LOW, VOL_SWEET_HIGH,
    MA_TREND, MA_BREAK,
    VOL_RATIO_MIN, VOL_RATIO_HARD_MIN,
    RSI_OVERSOLD_BONUS, RSI_MOMENTUM_BONUS, RSI_BLIND_PENALTY,
    RSI_OVERBOUGHT_PENALTY, VOL_RATIO_SWEET_BONUS,
    VOL_RATIO_DISTRIB_PENALTY, TOP_N_OUTPUT,
)

BASE_DIR = '~/oddindicators'
KLINE_DIR = os.path.join(BASE_DIR, 'data', 'klines_cache')
VOL_FILE = os.path.join(BASE_DIR, 'data', 'stock_volatility_tiers.json')

# ═══════ 回测区间（修改这里） ═══════
PICK_START = '2026-05-06'  # 选股起始日(含)
PICK_END   = '2026-06-04'  # 选股结束日(含)，验证日为PICK_END的次日

def load_kline_sliced(code, end_date):
    p = os.path.join(KLINE_DIR, f'{code}.json')
    if not os.path.exists(p):
        return None
    with open(p) as f:
        data = json.load(f)
    klines = data.get('klines', data) if isinstance(data, dict) else data
    sliced = [k for k in klines if k['date'] <= end_date]
    return sliced if len(sliced) >= 60 else None

def get_t_day_perf(code, t_date):
    p = os.path.join(KLINE_DIR, f'{code}.json')
    if not os.path.exists(p):
        return None
    with open(p) as f:
        data = json.load(f)
    klines = data.get('klines', data) if isinstance(data, dict) else data
    for k in klines:
        if k['date'] == t_date:
            return k
    return None

def score_stock(kl, amp):
    """复用buy_scanner V8.2的完整评分逻辑"""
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

    signals = []
    signal_score = 0

    if VOL_SWEET_LOW <= amp <= VOL_SWEET_HIGH:
        signal_score += 10
    elif amp > VOL_SWEET_HIGH:
        signal_score += 5

    if kdj_cross and j_val < 80:
        signal_score += 20
    elif kdj_cross:
        pass  # J高不加

    if above_ma60:
        signal_score += 15

    if vol_ratio >= VOL_RATIO_MIN:
        signal_score += 10

    if vol_break:
        signal_score += 25

    # V8.2 RSI调分
    if rsi < 30:
        signal_score += RSI_OVERSOLD_BONUS
    elif 50 <= rsi < 60:
        signal_score += RSI_MOMENTUM_BONUS
    elif 40 <= rsi < 50:
        signal_score -= RSI_BLIND_PENALTY
    elif rsi > 65:
        signal_score -= RSI_OVERBOUGHT_PENALTY

    # V8.2 量比调分
    if 2.0 <= vol_ratio <= 2.5:
        signal_score += VOL_RATIO_SWEET_BONUS
    elif vol_ratio > 2.5:
        signal_score -= VOL_RATIO_DISTRIB_PENALTY

    # 分级
    if signal_score >= 50 and kdj_cross and above_ma60 and vol_break:
        grade = '★★★'
    elif signal_score >= 35 and kdj_cross and above_ma60:
        grade = '★★'
    elif signal_score >= 20 and kdj_cross:
        grade = '★'
    else:
        return None

    return {
        'price': price, 'amp': round(amp, 4), 'score': signal_score,
        'grade': grade, 'rsi': round(rsi, 1), 'vol_ratio': round(vol_ratio, 2),
    }

def main():
    # 获取交易日列表
    with open(os.path.join(KLINE_DIR, '000001.json')) as f:
        ref = json.load(f)
    all_dates = [k['date'] for k in ref['klines']]
    start_idx = all_dates.index(PICK_START)
    end_idx = all_dates.index(PICK_END)
    pick_dates = all_dates[start_idx:end_idx+1]
    verify_dates = all_dates[start_idx+1:end_idx+2]

    print("V8.2 月度回测: {} ~ {}".format(pick_dates[0], verify_dates[-1]))
    print("选股日: {}天  验证日: {}天\n".format(len(pick_dates), len(verify_dates)))

    # 加载波动率
    with open(VOL_FILE) as f:
        vol_data = json.load(f)
    high = vol_data.get('high_volatility', {})
    mid = vol_data.get('mid_volatility', {})
    mid_plus = {c: v for c, v in mid.items() if v.get('avg_amp', 0) >= 0.05}
    candidates_pool = {**high, **mid_plus}

    all_results = []

    for t_minus1, t_day in zip(pick_dates, verify_dates):
        dt = datetime.strptime(t_day, '%Y-%m-%d')
        weekday = '一二三四五六日'[dt.weekday()]

        picks = []
        for code, info in candidates_pool.items():
            kl = load_kline_sliced(code, t_minus1)
            if not kl:
                continue
            result = score_stock(kl, info.get('avg_amp', 0))
            if result:
                result['code'] = code
                result['name'] = info.get('name', code)
                picks.append(result)

        picks.sort(key=lambda x: -x['score'])
        top = picks[:TOP_N_OUTPUT]

        if not top:
            all_results.append({'t_day': t_day, 'picks': [], 'wins': 0, 'total': 0, 'avg': 0})
            continue

        day_results = []
        for s in top:
            perf = get_t_day_perf(s['code'], t_day)
            if not perf:
                continue
            ret = (perf['close'] - perf['open']) / perf['open'] * 100
            day_results.append({**s, 't_day': t_day,
                'ret_open': ret,
                'max_gain': (perf['high'] - perf['open']) / perf['open'] * 100,
                'max_loss': (perf['low'] - perf['open']) / perf['open'] * 100,
            })

        wins = [r for r in day_results if r['ret_open'] > 0]
        avg = sum(r['ret_open'] for r in day_results) / len(day_results) if day_results else 0
        wr = len(wins) / len(day_results) * 100 if day_results else 0
        mark = '✅' if wr >= 50 else '❌'
        detail = '/'.join('{}{:+.1f}%'.format(r['name'], r['ret_open']) for r in day_results)
        print("  {} 周{} | 信号{}只 → TOP{} {} 胜率{:>3.0f}% 均{:+.2f}% ({})".format(
            t_day, weekday, len(picks), len(day_results), mark, wr, avg, detail))

        all_results.append({'t_day': t_day, 'picks': day_results,
            'wins': len(wins), 'total': len(day_results), 'avg': avg})

    # 汇总
    total_picks = sum(d['total'] for d in all_results)
    total_wins = sum(d['wins'] for d in all_results)
    all_rets = [r['ret_open'] for d in all_results for r in d['picks']]
    wr = total_wins / total_picks * 100 if total_picks else 0
    avg = sum(all_rets) / len(all_rets) if all_rets else 0

    print("\n" + "="*60)
    print("合计: {}笔 胜率{:.0f}% 均{:+.2f}% 最佳{:+.2f}% 最差{:+.2f}%".format(
        total_picks, wr, avg, max(all_rets), min(all_rets)))

    # 分组统计
    all_flat = [r for d in all_results for r in d['picks']]
    print("\n按评分: ", end='')
    for lo, hi in [(80,90),(90,100),(100,200)]:
        sub = [r for r in all_flat if lo <= r['score'] < hi]
        if sub:
            rets = [r['ret_open'] for r in sub]
            w = sum(1 for x in rets if x > 0)
            print("评分{}-{}: {}/{}={:.0f}% {:+.2f}%  ".format(
                lo, hi, w, len(sub), w/len(sub)*100, sum(rets)/len(rets)), end='')
    print()

    print("按量比: ", end='')
    for lo, hi, label in [(1.0,1.5,'1.0-1.5'),(1.5,2.0,'1.5-2.0'),(2.0,2.5,'2.0-2.5')]:
        sub = [r for r in all_flat if lo <= r['vol_ratio'] < hi]
        if sub:
            rets = [r['ret_open'] for r in sub]
            w = sum(1 for x in rets if x > 0)
            print("{}: {}/{}={:.0f}% {:+.2f}%  ".format(
                label, w, len(sub), w/len(sub)*100, sum(rets)/len(rets)), end='')
    print()

    # 盘中获利空间
    gains = [r['max_gain'] for r in all_flat]
    print("\n盘中触+2%: {}/{}={:.0f}%  触+3%: {}/{}={:.0f}%  触-3%: {}/{}={:.0f}%".format(
        sum(1 for g in gains if g >= 2), len(gains), sum(1 for g in gains if g >= 2)/len(gains)*100,
        sum(1 for g in gains if g >= 3), len(gains), sum(1 for g in gains if g >= 3)/len(gains)*100,
        sum(1 for r in all_flat if r['max_loss'] <= -3), len(gains),
        sum(1 for r in all_flat if r['max_loss'] <= -3)/len(gains)*100))

if __name__ == '__main__':
    main()
