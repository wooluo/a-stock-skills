#!/usr/bin/env python3
"""
大资金暴量抄底信号 v3 — 金标准（宁缺毋滥）
对标立讯精密4/8信号(量比3.4x/超跌-30%/成交8.5亿→后续+19%)

金标准条件: 量比≥3x + 超跌≥25% + 次日收阳 + 成交额≥3亿
评分: S级≥55 | A级40-54 | B级<40

用法:
  python3 big_money_scan.py                  # 全市场近5日（金标准）
  python3 big_money_scan.py --days 10        # 近10日
  python3 big_money_scan.py 002475           # 单只股票回测
  python3 big_money_scan.py --top 30         # 显示TOP30
  python3 big_money_scan.py --relaxed        # 宽松模式(量比≥2.5+超跌≥15%)
"""

import sys
import os
import json
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, '/home/wooluo/oddindicators/scripts')
sys.path.insert(0, '/home/wooluo/.local/lib/python3.12/site-packages')

from cache_reader import StockData


def scan_stock_gold(sd, code, name, days=5, relaxed=False):
    """金标准扫描：量比≥3x + 超跌≥25% + 次日收阳 + 成交额≥3亿"""
    klines = sd.get_klines(code)
    if len(klines) < 120:
        return []

    results = []
    start = max(120, len(klines) - days)

    vol_threshold = 2.5 if relaxed else 3.0
    drop_threshold = -15 if relaxed else -25
    amount_threshold = 200000000 if relaxed else 300000000  # 2亿 / 3亿

    for i in range(start, len(klines)):
        k = klines[i]

        # 量比
        pre_vols = [klines[j]['volume'] for j in range(i - 20, i)]
        pre_avg = sum(pre_vols) / len(pre_vols)
        if pre_avg == 0:
            continue
        vol_ratio = k['volume'] / pre_avg
        if vol_ratio < vol_threshold:
            continue

        # 下影线 + 涨跌幅
        chg = (k['close'] - k['open']) / k['open'] * 100 if k['open'] > 0 else 0
        body_low = min(k['open'], k['close'])
        lower_shadow = (body_low - k['low']) / k['open'] * 100 if k['open'] > 0 else 0

        # 近5日创60日新低
        recent_new_low = False
        for j in range(max(i - 5, 60), i + 1):
            j_low60 = min(klines[m]['low'] for m in range(max(j - 60, 0), j))
            if klines[j]['low'] <= j_low60 * 1.01:
                recent_new_low = True
                break
        if not recent_new_low:
            continue

        # 超跌（距60日高点）
        high_60 = max(klines[j]['high'] for j in range(i - 60, i))
        low_pct = (k['low'] - high_60) / high_60 * 100 if high_60 > 0 else 0
        if low_pct > drop_threshold:
            continue

        # 成交额
        turnover = k['volume'] * k['close']
        if turnover < amount_threshold:
            continue

        # 次日确认
        confirmed = False
        next_chg = 0
        fwd3 = None
        if i + 1 < len(klines):
            confirmed = klines[i + 1]['close'] > klines[i + 1]['open']
            next_chg = (klines[i + 1]['close'] - k['close']) / k['close'] * 100
        if i + 3 < len(klines):
            fwd3 = (klines[i + 3]['close'] - k['close']) / k['close'] * 100

        # 评分
        score = 0
        score += 10 if vol_ratio >= 3 else 0
        score += 10 if vol_ratio >= 4 else 0
        score += 10 if vol_ratio >= 5 else 0
        score += 8 if lower_shadow >= 2 else 0
        score += 8 if lower_shadow >= 4 else 0
        score += 7 if chg > 0 else 0
        score += 8 if chg >= 3 else 0
        score += 10 if low_pct <= -20 else 0
        score += 7 if low_pct <= -30 else 0
        score += 5 if turnover >= 500000000 else 0
        score += 10 if confirmed else 0

        results.append({
            'name': name, 'code': code,
            'date': k['date'], 'price': k['close'], 'low': k['low'],
            'vol_ratio': round(vol_ratio, 1),
            'lower_shadow': round(lower_shadow, 1),
            'chg': round(chg, 1),
            'low_pct': round(low_pct, 1),
            'turnover_yi': round(turnover / 100000000, 1),
            'confirmed': confirmed,
            'next_chg': round(next_chg, 1),
            'fwd3': round(fwd3, 1) if fwd3 is not None else None,
            'score': score,
        })

    return results


def main():
    parser = argparse.ArgumentParser(description='大资金暴量抄底信号v3(金标准)')
    parser.add_argument('codes', nargs='*', help='股票代码(不填=全市场)')
    parser.add_argument('--days', type=int, default=5, help='扫描最近N天(默认5)')
    parser.add_argument('--top', type=int, default=20, help='显示TOP N(默认20)')
    parser.add_argument('--relaxed', action='store_true', help='宽松模式(量比≥2.5+超跌≥15%)')
    args = parser.parse_args()

    sd = StockData()
    pool = sd.get_pool()
    total = len(pool)
    all_gold = []

    if args.codes:
        total = len(args.codes)
        for code in args.codes:
            name = pool.get(code, '未知')
            results = scan_stock_gold(sd, code, name, args.days, args.relaxed)
            all_gold.extend(results)
    else:
        for i, (code, name) in enumerate(pool.items()):
            if i % 500 == 0:
                print(f"  扫描进度: {i}/{total} ({i/total*100:.0f}%)", file=sys.stderr)
            try:
                results = scan_stock_gold(sd, code, name, args.days, args.relaxed)
                all_gold.extend(results)
            except:
                pass

    all_gold.sort(key=lambda x: x['score'], reverse=True)

    mode = "宽松" if args.relaxed else "金标准"
    confirmed = [r for r in all_gold if r['confirmed']]
    unconfirmed = [r for r in all_gold if not r['confirmed']]

    print()
    print("=" * 90)
    print(f"🔍 大资金暴量抄底信号 v3 — {mode}（宁缺毋滥）")
    print("=" * 90)
    print(f"对标: 立讯4/8 — 量比3.4x 超跌-30% 成交8.5亿 → 后续+19%")
    print(f"扫描: {total}只 | 命中: {len(all_gold)}只 | 次日确认✅: {len(confirmed)}只 | 未确认❌: {len(unconfirmed)}只")
    print()

    if confirmed:
        print(f"⭐⭐⭐ 次日确认✅的金标准（真大资金抄底）{len(confirmed)}只")
        print(f"{'名称':>8} {'代码':>6} {'日期':>12} {'价':>7} {'量比':>5} {'超跌':>7} {'成交额':>7} {'涨跌':>6} {'3日':>7} {'评分':>3}")
        print("-" * 90)
        for r in confirmed[:args.top]:
            fwd = f"{r['fwd3']:>+5.1f}%" if r['fwd3'] is not None else 'N/A'
            print(f"{r['name']:>8} {r['code']:>6} {r['date']:>12} {r['price']:>7.2f} "
                  f"{r['vol_ratio']:>4.1f}x {r['low_pct']:>+6.1f}% {r['turnover_yi']:>6.1f}亿 "
                  f"{r['chg']:>+5.1f}% {fwd:>7} {r['score']:>3}")
        print()

    if unconfirmed:
        print(f"⚠️ 次日未确认（观察）{len(unconfirmed)}只")
        for r in unconfirmed[:10]:
            fwd = f"{r['fwd3']:>+5.1f}%" if r['fwd3'] is not None else 'N/A'
            print(f"  {r['name']:>8} {r['code']:>6} {r['price']:>7.2f} {r['vol_ratio']:>4.1f}x "
                  f"{r['low_pct']:>+6.1f}% {r['turnover_yi']:>6.1f}亿 {fwd:>7}")
        print()

    if not all_gold:
        print("📌 今日无金标准信号（宁缺毋滥）\n")

    # 评分分布
    s_count = sum(1 for r in all_gold if r['score'] >= 55)
    a_count = sum(1 for r in all_gold if 40 <= r['score'] < 55)
    b_count = len(all_gold) - s_count - a_count
    if all_gold:
        print(f"评分分布: S级(≥55){s_count}只 | A级(40-54){a_count}只 | B级(<40){b_count}只")

    # 保存
    result_path = '/home/wooluo/oddindicators/data/big_money_signals.json'
    with open(result_path, 'w') as f:
        json.dump({'gold': all_gold, 'mode': mode}, f, ensure_ascii=False, indent=2)
    print(f"结果已保存: {result_path}")

    sd.close()


if __name__ == '__main__':
    main()
