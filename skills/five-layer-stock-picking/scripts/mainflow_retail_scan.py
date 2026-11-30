#!/usr/bin/env python3
"""主力进散户出全市场扫描脚本
用法: cd ~/oddindicators && bash -i -c 'env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY python3 path/to/mainflow_retail_scan.py'

依赖: thsdk (需bash -i -c加载THS环境变量), 本地K线缓存 ~/oddindicators/data/klines_cache/
输出: JSON结果文件 + 控制台TOP报告

⚠️ 字段名碰撞: '主力资金流向' in k 会匹配排名基数等伪字段，必须用 '排名' not in k 排除
"""

import json, os, sys, time
import pandas as pd

# === 配置 ===
CACHE_DIR = os.path.expanduser('~/oddindicators/data/klines_cache')
OUTPUT_FILE = '/tmp/mainflow_results.json'
TOP_N = 20  # 输出TOP N

def load_klines(code):
    """加载本地K线缓存，返回DataFrame或None"""
    fpath = os.path.join(CACHE_DIR, f'{code}.json')
    if not os.path.exists(fpath):
        return None
    with open(fpath) as f:
        d = json.load(f)
    klines = d.get('klines', [])
    if not klines:
        return None
    df = pd.DataFrame(klines)
    df['date'] = pd.to_datetime(df['date'])
    for c in ['open', 'high', 'low', 'close']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    if 'volume' not in df.columns and 'vol' in df.columns:
        df['volume'] = df['vol'].astype(float)
    elif 'volume' in df.columns:
        df['volume'] = df['volume'].astype(float)
    return df.sort_values('date').reset_index(drop=True)

def score_stock(code, main_flow_yi, retail_val, df):
    """多维度评分（60分制）"""
    if df is None or len(df) < 20:
        return 0
    
    last = df.iloc[-1]
    close = last['close']
    
    # RSI(14)
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta).where(delta < 0, 0).rolling(14).mean()
    rsi = 100 - 100 / (1 + gain.iloc[-1] / loss.iloc[-1]) if loss.iloc[-1] != 0 else 50
    
    # 5日涨幅
    if len(df) >= 6:
        gain_5d = (close / df.iloc[-6]['close'] - 1) * 100
    else:
        gain_5d = 0
    
    # 量比
    vol_ma5 = df['volume'].tail(5).mean()
    vol_ratio = df.iloc[-1]['volume'] / vol_ma5 if vol_ma5 > 0 else 1
    
    # 均线多头排列
    ma5 = df['close'].tail(5).mean()
    ma10 = df['close'].tail(10).mean()
    ma20 = df['close'].tail(20).mean()
    ma60 = df['close'].tail(60).mean() if len(df) >= 60 else ma20
    bullish_align = sum([close > ma5, close > ma10, close > ma20, close > ma60])
    
    score = 0
    
    # 主力流入金额（+40）
    if main_flow_yi >= 10:
        score += 40
    elif main_flow_yi >= 5:
        score += 35
    elif main_flow_yi >= 2:
        score += 28
    elif main_flow_yi >= 0.5:
        score += 18
    
    # 5日涨幅在甜点区（+15）
    if 0 <= gain_5d <= 15:
        score += 15
    elif 0 < gain_5d <= 25:
        score += 10
    elif gain_5d > 25:
        score -= 10  # 过热扣分
    
    # RSI（+10）
    if 40 <= rsi <= 70:
        score += 10
    elif rsi > 80:
        score -= 15  # 超买扣分
    
    # 多头排列（+10）
    score += min(bullish_align, 4) * 2.5
    
    return round(max(0, score), 1)

def main():
    sys.path.insert(0, os.path.expanduser('~/.local/lib/python3.12/site-packages'))
    from thsdk import THS
    
    print("连接thsdk...")
    ths = THS()
    ths.connect()
    
    print("问财查询: 主力进+散户出全市场...")
    r = ths.wencai_nlp(
        "今日dde散户数量小于0，近5日主力资金净流入，"
        "非ST，非停牌，流通市值大于30亿，"
        "按近5日主力资金净流入从大到小排序"
    )
    time.sleep(2)
    
    if not r.data:
        print("问财返回空数据")
        ths.disconnect()
        return
    
    print(f"问财返回 {len(r.data)} 只股票")
    
    results = []
    for item in r.data:
        name = item.get('股票简称', item.get('股票名称', ''))
        code_raw = item.get('股票代码', '')
        code = ''.join(c for c in code_raw if c.isdigit())[:6]
        
        # ⚠️ 主力资金流向提取（必须排除含'排名'的伪字段）
        main_flow = 0
        for k, v in item.items():
            if '主力资金流向' in k and '排名' not in k:
                main_flow = float(v) / 1e8  # 元→亿元
                break
        
        # 散户数量
        retail = None
        for k, v in item.items():
            if 'dde散户数量' in k:
                retail = float(v)
                break
        
        # 本地K线验证+评分
        df = load_klines(code)
        
        last_close = df.iloc[-1]['close'] if df is not None and len(df) > 0 else 0
        rsi = None
        gain_5d = None
        if df is not None and len(df) >= 15:
            delta = df['close'].diff()
            gain_s = delta.where(delta > 0, 0).rolling(14).mean()
            loss_s = (-delta).where(delta < 0, 0).rolling(14).mean()
            rsi = round(100 - 100 / (1 + gain_s.iloc[-1] / loss_s.iloc[-1]), 1) if loss_s.iloc[-1] != 0 else 50
            gain_5d = round((df.iloc[-1]['close'] / df.iloc[-6]['close'] - 1) * 100, 2) if len(df) >= 6 else 0
        
        score = score_stock(code, main_flow, retail, df) if main_flow > 0 else 0
        
        results.append({
            'code': code,
            'name': name,
            'main_flow_yi': round(main_flow, 2),
            'retail': retail,
            'price': round(last_close, 2),
            'rsi': rsi,
            'gain_5d': gain_5d,
            'score': score,
        })
    
    ths.disconnect()
    
    # 排序
    valid = [r for r in results if r['main_flow_yi'] > 0]
    valid.sort(key=lambda x: x['score'], reverse=True)
    
    # 保存
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(valid, f, ensure_ascii=False, indent=2, default=str)
    
    # 输出TOP报告
    print(f"\n有效主力流入: {len(valid)} 只")
    print(f"评分≥60: {sum(1 for r in valid if r['score'] >= 60)} 只")
    print(f"\n{'='*50}")
    print(f"TOP {TOP_N} 主力进散户出")
    print(f"{'='*50}")
    
    for i, r in enumerate(valid[:TOP_N]):
        icon = '🔥' if r['score'] >= 75 else '✅' if r['score'] >= 60 else '⚠️'
        print(f"  {i+1:2d}. {icon}{r['code']} {r['name']:6s} | {r['score']:4.0f}分 | +{r['main_flow_yi']:.2f}亿 | 散户{r['retail']} | RSI{r['rsi']} 5日{r['gain_5d']}%")
    
    print(f"\n结果已保存: {OUTPUT_FILE}")

if __name__ == '__main__':
    main()
