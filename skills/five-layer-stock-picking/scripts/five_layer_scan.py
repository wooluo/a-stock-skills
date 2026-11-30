#!/usr/bin/env python3
"""
五层选股批量筛选脚本
用法: python3 five_layer_scan.py 002428 002297 300131
输出每只股票的五层判定结果
依赖: 本地K线缓存 ~/oddindicators/data/klines_cache/{code}.json
注意: 资金面/散户/筹码数据需通过thsdk问财查询(另跑)，本脚本只做K线层面分析
"""
import json, sys, os
import pandas as pd
import numpy as np

CACHE_DIR = os.path.expanduser('~/oddindicators/data/klines_cache')

def load_klines(code):
    with open(f'{CACHE_DIR}/{code}.json') as f:
        d = json.load(f)
    name = d.get('name', code)
    df = pd.DataFrame(d['klines'])
    df['date'] = pd.to_datetime(df['date'])
    for c in ['open', 'high', 'low', 'close']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    if 'volume' in df.columns:
        df['volume'] = df['volume'].astype(float)
    elif 'vol' in df.columns:
        df['volume'] = df['vol'].astype(float)
    return name, df.sort_values('date').reset_index(drop=True)


def analyze(code):
    name, df = load_klines(code)
    last = df.iloc[-1]

    # 均线
    df['MA5'] = df['close'].rolling(5).mean()
    df['MA10'] = df['close'].rolling(10).mean()
    df['MA20'] = df['close'].rolling(20).mean()
    df['MA60'] = df['close'].rolling(60).mean()
    last = df.iloc[-1]

    above = sum([
        last['close'] > last['MA5'],
        last['close'] > last['MA10'],
        last['close'] > last['MA20'],
        last['close'] > last['MA60'],
    ])

    # 量价
    df['vol_ma5'] = df['volume'].rolling(5).mean()
    df['vol_ratio'] = df['volume'] / df['vol_ma5']
    df['gain_5d'] = df['close'].pct_change(5) * 100
    df['speed'] = df['close'].pct_change(1).rolling(5).mean() * 100

    # RSI
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta).where(delta < 0, 0).rolling(14).mean()
    df['rsi'] = 100 - 100 / (1 + gain / loss)
    last = df.iloc[-1]

    # 量价判定
    vr = last['vol_ratio']
    spd = last['speed']
    if vr > 1.3 and spd > 0.5:
        if last['rsi'] > 70 or last['gain_5d'] > 15:
            vp = "放量加速末段"
            vp_pass = False
        else:
            vp = "放量加速初段"
            vp_pass = True
    elif vr < 0.8 and spd > 0.5:
        vp = "缩量加速(背离)"
        vp_pass = False
    elif vr < 0.8 and abs(spd) < 0.3:
        vp = "缩量蓄势"
        vp_pass = True
    elif vr > 1.3 and spd < 0:
        vp = "放量滞涨(出货)"
        vp_pass = False
    else:
        vp = "正常"
        vp_pass = True

    # 周线
    df['year'] = df['date'].dt.year.astype(int)
    df['week'] = df['date'].dt.isocalendar().week.astype(int)
    weekly = df.groupby(['year', 'week']).agg({'close': 'last'}).reset_index()
    wk_trend = weekly['close'].iloc[-1] > weekly['close'].iloc[-4]

    # 月线
    df['month'] = df['date'].dt.month.astype(int)
    monthly = df.groupby(['year', 'month']).agg({'close': 'last'}).reset_index()
    mo_trend = monthly['close'].iloc[-1] > monthly['close'].iloc[-3]

    # VWAP
    r60 = df.tail(60)
    vwap = (r60['close'] * r60['volume']).sum() / r60['volume'].sum()

    daily_pass = above >= 3
    kline_pass = daily_pass and wk_trend and mo_trend

    result = {
        'code': code,
        'name': name,
        'close': round(last['close'], 2),
        'vol_ratio': round(last['vol_ratio'], 1),
        'gain_5d': round(last['gain_5d'], 1),
        'rsi': round(last['rsi'], 0),
        'volume_price': vp,
        'vp_pass': vp_pass,
        'above': f"{above}/4",
        'MA5': round(last['MA5'], 2),
        'MA10': round(last['MA10'], 2),
        'MA20': round(last['MA20'], 2),
        'MA60': round(last['MA60'], 2),
        'weekly_trend': wk_trend,
        'monthly_trend': mo_trend,
        'kline_pass': kline_pass,
        'vwap': round(vwap, 2),
        'vwap_diff': round((last['close'] / vwap - 1) * 100, 1),
        'high_30d': round(df['high'].tail(30).max(), 2),
        'low_30d': round(df['low'].tail(30).min(), 2),
        'sl_3pct': round(last['close'] * 0.97, 2),
    }
    return result


def format_report(r):
    lines = []
    lines.append(f"{r['code']} {r['name']} @{r['close']}")
    vp_icon = "✅" if r['vp_pass'] else "❌"
    kl_icon = "✅" if r['kline_pass'] else "❌"
    lines.append(f"  {vp_icon} 量价:{r['volume_price']} 量比{r['vol_ratio']}x 5日{r['gain_5d']:+.1f}% RSI{r['rsi']:.0f}")
    wk = "向上" if r['weekly_trend'] else "向下"
    mo = "向上" if r['monthly_trend'] else "向下"
    lines.append(f"  {kl_icon} K线: 均{r['above']} 周{wk} 月{mo}")
    lines.append(f"     MA5={r['MA5']} MA10={r['MA10']} MA20={r['MA20']} MA60={r['MA60']}")
    lines.append(f"     VWAP={r['vwap']}(偏离{r['vwap_diff']:+.1f}%) 30日H={r['high_30d']} L={r['low_30d']}")
    lines.append(f"     止损-3%={r['sl_3pct']}")
    lines.append("")
    return '\n'.join(lines)


if __name__ == '__main__':
    codes = sys.argv[1:]
    if not codes:
        print("用法: python3 five_layer_scan.py 002428 002297 300131")
        sys.exit(1)

    print("=" * 55)
    print("五层选股批量筛选（K线层面）")
    print("⚠️ 资金面/散户/筹码数据需通过thsdk问财另行查询")
    print("=" * 55)
    print()

    for code in codes:
        try:
            r = analyze(code)
            print(format_report(r))
        except Exception as e:
            print(f"{code} 错误: {e}\n")
