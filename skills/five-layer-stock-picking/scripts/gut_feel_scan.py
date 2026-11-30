#!/usr/bin/env python3
"""盘感快速选股：全市场轻量预筛（纯本地K线缓存，无需API调用）

评分维度：
  +30 多头排列(MA5>MA10>MA20>MA60)
  +15 站上3+均线(非完美排列)
  +20 量比在甜点区1.0-2.5
  -10 量比>2.5暴量
  +15 RSI 40-70适中
  -15 RSI>80超买
  +15 5日涨幅0-15%温和
  -5 5日涨幅>15%
  +10 MACD DIF>0
  -5 DIF<0
  +5 周线向上
  -10 周线向下
  +5 月线向上

用法：
  cd ~/oddindicators && python3 gut_feel_scan.py           # 全市场扫描
  cd ~/oddindicators && python3 gut_feel_scan.py 50          # 只输出TOP50
  cd ~/oddindicators && python3 gut_feel_scan.py 50 /tmp/out.json  # 保存TOP50到文件
"""
import json, os, glob, sys

CACHE_DIR = os.environ.get('KLINE_CACHE_DIR', os.path.expanduser('~/oddindicators/data/klines_cache'))

def load_klines(code):
    path = os.path.join(CACHE_DIR, f'{code}.json')
    if not os.path.exists(path):
        return None
    with open(path) as f:
        d = json.load(f)
    klines = d.get('klines', [])
    if not klines:
        return None
    return klines

def calc_metrics(klines):
    k = klines[-120:]
    n = len(k)
    if n < 60:
        return None

    closes = [float(x['close']) for x in k]
    volumes = [float(x.get('volume', x.get('vol', 0))) for x in k]

    last_close = closes[-1]
    vol_ma5 = sum(volumes[-6:-1]) / 5 if n >= 6 else sum(volumes[-5:]) / min(n, 5)
    vol_ratio = volumes[-1] / vol_ma5 if vol_ma5 > 0 else 0
    gain_5d = (closes[-1] / closes[-6] - 1) * 100 if n >= 6 else 0

    # RSI(14)
    delta = [closes[i] - closes[i-1] for i in range(1, n)]
    gains = [d if d > 0 else 0 for d in delta]
    losses = [-d if d < 0 else 0 for d in delta]
    avg_gain = sum(gains[:14]) / 14
    avg_loss = sum(losses[:14]) / 14 if sum(losses[:14]) > 0 else 0.001
    rsi = 100 - 100 / (1 + avg_gain / avg_loss)

    ma5 = sum(closes[-5:]) / 5
    ma10 = sum(closes[-10:]) / 10
    ma20 = sum(closes[-20:]) / 20
    ma60 = sum(closes[-60:]) / 60

    above = sum([last_close > ma5, last_close > ma10, last_close > ma20, last_close > ma60])
    bullish_align = ma5 > ma10 > ma20 > ma60
    weekly_ok = closes[-1] > closes[-21] if n >= 21 else True
    monthly_ok = closes[-1] > closes[-60] if n >= 60 else True

    # MACD DIF (简化EMA)
    ema12 = closes[-1]
    ema26 = closes[-1]
    for c in closes[:-1][::-1]:
        ema12 = c * 2/13 + ema12 * 11/13
        ema26 = c * 2/27 + ema26 * 25/27
    dif = ema12 - ema26

    return {
        'close': last_close, 'vol_ratio': round(vol_ratio, 2),
        'gain_5d': round(gain_5d, 2), 'rsi': round(rsi, 1),
        'ma5': round(ma5, 2), 'ma10': round(ma10, 2),
        'ma20': round(ma20, 2), 'ma60': round(ma60, 2),
        'above_count': above, 'bullish_align': bullish_align,
        'weekly_ok': weekly_ok, 'monthly_ok': monthly_ok,
        'dif': round(dif, 3),
    }

def score_and_filter(m):
    if m is None:
        return None
    score = 0
    reasons = []
    if m['bullish_align']:
        score += 30; reasons.append('多头排列')
    elif m['above_count'] >= 3:
        score += 15; reasons.append(f'站上{m["above_count"]}均线')

    vr = m['vol_ratio']
    if 1.0 <= vr <= 2.5:
        score += 20; reasons.append(f'量比{vr}甜点')
    elif vr > 2.5:
        score -= 10; reasons.append(f'量比{vr}过激')

    rsi = m['rsi']
    if 40 <= rsi <= 70:
        score += 15; reasons.append(f'RSI{rsi}适中')
    elif rsi > 80:
        score -= 15; reasons.append(f'RSI{rsi}超买')

    g5 = m['gain_5d']
    if 0 < g5 <= 15:
        score += 15; reasons.append(f'5日+{g5}%温和')
    elif g5 > 15:
        score -= 5

    if m['dif'] > 0:
        score += 10; reasons.append('MACD看多')
    else:
        score -= 5

    if m['weekly_ok']:
        score += 5; reasons.append('周线向上')
    else:
        score -= 10
    if m['monthly_ok']:
        score += 5; reasons.append('月线向上')

    return {'score': min(score, 100), 'reasons': reasons}

def main():
    top_n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    out_file = sys.argv[2] if len(sys.argv) > 2 else None

    candidates = []
    total = skipped = 0

    for fp in glob.glob(os.path.join(CACHE_DIR, '*.json')):
        code = os.path.basename(fp).replace('.json', '')
        total += 1
        klines = load_klines(code)
        if klines is None:
            skipped += 1; continue
        metrics = calc_metrics(klines)
        if metrics is None:
            skipped += 1; continue
        result = score_and_filter(metrics)
        if result and result['score'] >= 50:
            with open(fp) as f:
                d = json.load(f)
            name = d.get('name', d.get('code_name', code))
            candidates.append({
                'code': code, 'name': name,
                'score': result['score'], 'close': metrics['close'],
                'vol_ratio': metrics['vol_ratio'],
                'gain_5d': metrics['gain_5d'],
                'rsi': metrics['rsi'],
                'dif': metrics['dif'],
                'above_count': metrics['above_count'],
                'bullish_align': metrics['bullish_align'],
                'reasons': result['reasons'],
            })

    candidates.sort(key=lambda x: -x['score'])

    print(f"扫描: {total}只 跳过: {skipped} 候选(>=50分): {len(candidates)}只\n")
    for i, s in enumerate(candidates[:top_n]):
        align = '排列' if s['bullish_align'] else f'{s["above_count"]}/4'
        print(f"  {i+1:2d}. {s['code']} {s['name']:<8s} {s['score']:3d}分 "
              f"@{s['close']:.2f} 量比{s['vol_ratio']} 5日{s['gain_5d']:+.1f}% "
              f"RSI{s['rsi']} DIF{s['dif']:+.3f} 均{align}")

    if out_file:
        with open(out_file, 'w') as f:
            json.dump(candidates[:max(top_n, 50)], f, ensure_ascii=False, indent=2)
        print(f"\nTOP{max(top_n, 50)}已保存: {out_file}")

if __name__ == '__main__':
    main()
