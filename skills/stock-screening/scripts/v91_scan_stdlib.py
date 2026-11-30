#!/usr/bin/env python3
"""
V9.1 纯stdlib扫描器（无pandas替代方案）

用途：当台式机venv无pandas，buy_scanner_v9.py无法运行时使用。
直接读取 K线缓存 JSON，计算评分、过滤、输出前25名。

用法：
  cd ~/oddindicators && python3 /path/to/v91_scan_stdlib.py

输出：大盘判定 + TOP25候选 + 持仓评分
"""
import json, os, math, urllib.request
from datetime import datetime

cache_dir = os.path.expanduser('~/oddindicators/data/klines_cache')

# ── 量价字段兼容读取 ──
def get_vol(k):
    """获取成交量（股数），兼容 vol(手) 和 volume(股数)"""
    v = k.get('volume')
    if v and v > 0: return float(v)
    v = k.get('vol')
    if v and v > 0: return float(v) * 100
    return 0

def get_amount(k):
    """获取成交额（元），兼容 amount 和从成交量估算"""
    a = k.get('amount')
    if a and a > 0: return float(a)
    vol = get_vol(k)
    close = float(k.get('close', 0))
    if vol and close: return vol * close
    return 0

def calc_rsi(closes, period=14):
    if len(closes) < period + 1: return 50.0
    gains = losses = 0
    for i in range(-period, 0):
        diff = closes[i] - closes[i-1]
        if diff >= 0: gains += diff
        else: losses += abs(diff)
    avg_g = gains / period
    avg_l = losses / period if losses else 1e-10
    rs = avg_g / avg_l if avg_l else 0
    return 100 - 100 / (1 + rs)

def main():
    # ── 拉上证大盘 ──
    print("═══ 大盘判定 ═══")
    url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,30,qfq'
    try:
        resp = urllib.request.urlopen(url, timeout=10)
        data = json.loads(resp.read())
        sh_klines = data['data']['sh000001']['day']
        sh_closes = [float(k[2]) for k in sh_klines[-10:]]
        sh_close = float(sh_klines[-1][2])
        ma10_val = sum(sh_closes) / 10
        print(f"  上证: {sh_close:.2f}  MA10: {ma10_val:.2f}  {'✅ 可操作' if sh_close > ma10_val else '⛔ 空头不开仓'}")
    except Exception as e:
        print(f"  拉大盘失败: {e}")
        sh_close = ma10_val = 0

    files = [f for f in os.listdir(cache_dir) if f.endswith('.json')]
    print(f"\n═══ V9.1 扫描 {len(files)} 只 ═══")

    results = []
    skipped = {'vol_low': 0, 'overbought': 0, 'score_low': 0, 'data_err': 0, 'points': 0}

    for fname in files:
        code = fname.replace('.json', '')
        try:
            with open(os.path.join(cache_dir, fname)) as f:
                d = json.load(f)
        except: skipped['data_err'] += 1; continue
        klines = d.get('klines', [])
        if len(klines) < 20: skipped['points'] += 1; continue
        name = d.get('name', code)
        last = klines[-1]
        price = float(last['close'])
        cls = [float(k['close']) for k in klines[-21:]]

        # 量比
        amt_now = get_amount(last)
        prev_amts = [get_amount(k) for k in klines[-6:-1]]
        avg_amt = sum(prev_amts) / len(prev_amts) if prev_amts else 0
        vol_ratio = (amt_now / avg_amt) if avg_amt > 0 else 0

        # 波动率
        if len(cls) >= 21:
            returns = [(cls[i] - cls[i-1]) / cls[i-1] for i in range(-20, 0)]
            mean_r = sum(returns) / len(returns)
            var_r = sum((r - mean_r)**2 for r in returns) / len(returns)
            vol_pct = math.sqrt(var_r) * math.sqrt(252)
        else:
            vol_pct = 0.15

        close_5ago = float(klines[-6]['close']) if len(klines) >= 6 else price
        gain_5d = (price - close_5ago) / close_5ago
        high = float(last.get('high', price))
        low = float(last.get('low', price))
        ma10_price = sum(cls[-10:]) / 10
        above_ma10 = price > ma10_price
        rsi = calc_rsi(cls)

        # ── V9.1 评分 ──
        score = 0
        if above_ma10:
            score += 20
            ma10_5ago = sum(cls[-15:-5]) / 10
            ms = (ma10_price - ma10_5ago) / ma10_5ago if ma10_5ago else 0
            score += 20 if ms > 0.01 else (10 if ms > 0 else 5)
        elif vol_ratio > 1.5: score += 10

        if vol_ratio > 2.5: score += 30
        elif vol_ratio > 2.0: score += 25
        elif vol_ratio > 1.8: score += 20
        elif vol_ratio > 1.5: score += 15
        elif vol_ratio > 1.2: score += 10
        elif vol_ratio >= 1.0: score += 5

        if vol_pct >= 0.3: score += 15
        elif vol_pct >= 0.2: score += 10
        elif vol_pct >= 0.12: score += 5

        if 40 <= rsi <= 60: score += 15
        elif 30 <= rsi < 40: score += 10
        elif 60 < rsi <= 70: score += 5

        # 过滤
        if gain_5d > 0.15: skipped['overbought'] += 1; continue
        if rsi > 70: skipped['overbought'] += 1; continue
        if vol_ratio < 1.0: skipped['vol_low'] += 1; continue
        if score < 75 or score > 99: skipped['score_low'] += 1; continue

        results.append({
            'code': code, 'name': name, 'price': price, 'score': score,
            'rsi': round(rsi, 1), 'vol_ratio': round(vol_ratio, 2),
            'gain_5d': round(gain_5d*100, 1), 'above_ma10': above_ma10,
            'amp': round((high-low)/low*100, 2) if low else 0,
        })

    print(f"  跳过: 量比<1.0={skipped['vol_low']}  超买={skipped['overbought']}  评分区间外={skipped['score_low']}  数据错={skipped['data_err']}  点数不足={skipped['points']}")
    results.sort(key=lambda x: (-x['score'], x['vol_ratio']))
    print(f"  命中: {len(results)} 只")

    print(f"\n🎯 V9.1 TOP25（评分75-99 | 上证{sh_close:.0f}<MA10{ma10_val:.0f} ⛔空头)" if sh_close < ma10_val else f"\n🎯 V9.1 TOP25")
    if results:
        print(f"{'评分':>3} {'代码':>8} {'名称':<10} {'现价':>7} {'RSI':>4} {'量比':>5} {'5日%':>5} {'MA10':>6}")
        print("─" * 55)
        for r in results[:25]:
            m = '📈' if r['above_ma10'] else '⚠'
            print(f" {r['score']:>3} {r['code']:>8} {r['name']:<10} {r['price']:>7.2f} {r['rsi']:>4.1f} {r['vol_ratio']:>5.2f} {r['gain_5d']:>+5.1f} {m}")
    else:
        print("（无命中，全部被过滤）")

if __name__ == '__main__':
    main()
