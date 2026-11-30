#!/usr/bin/env python3
"""Step 2+3: 搜正股代码 + 判断正股趋势
输入: /tmp/cb_prices.json (Step 1输出)
输出: JSON到stdout, 按趋势评分排序
"""
import json, urllib.request, urllib.parse, re, sys
from mootdx.quotes import Quotes

client = Quotes.factory(market='std')

def search_stock(keyword):
    """用腾讯smartbox搜正股"""
    try:
        url = f"https://smartbox.gtimg.cn/s3/?v=2&q={urllib.parse.quote(keyword)}&t=all"
        req = urllib.request.Request(url)
        req.add_header('User-Agent', 'Mozilla/5.0')
        resp = urllib.request.urlopen(req, timeout=5)
        raw = resp.read().decode('gbk', 'ignore')
        for part in raw.split('^'):
            m = re.search(r'(sz|sh)~(\d{6})~(.+?)~.*?GP-A', part)
            if m:
                return m.group(2), m.group(3)
    except:
        pass
    return None, None

def get_trend(stock_code):
    """用mootdx获取正股趋势评分"""
    try:
        df = client.bars(symbol=stock_code, frequency=9, offset=30)
        if df is None or len(df) < 5:
            return None
        closes = df['close'].values
        vols = df['vol'].values
        last = closes[-1]
        prev = closes[-2]
        chg = (last - prev) / prev * 100

        ma5 = sum(closes[-5:]) / 5
        ma10 = sum(closes[-10:]) / 10 if len(closes) >= 10 else 0
        ma20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else 0

        if ma20 > 0 and last > ma5 > ma10 > ma20:
            trend, score = "完美多头", 100
        elif ma10 > 0 and last > ma5 > ma10:
            trend, score = "多头", 80
        elif ma5 > 0 and last > ma5:
            trend, score = "短多", 60
        elif ma10 > 0 and ma5 > ma10:
            trend, score = "震荡偏多", 50
        else:
            trend, score = "空头", 20

        vol_avg = sum(vols[-5:]) / 5
        vol_ratio = vols[-1] / vol_avg if vol_avg > 0 else 1

        return {
            'close': round(last, 2), 'chg': round(chg, 2),
            'trend': trend, 'score': score,
            'ma5': round(ma5, 2), 'ma10': round(ma10, 2),
            'ma20': round(ma20, 2), 'vol_ratio': round(vol_ratio, 2),
        }
    except:
        return None

with open('/tmp/cb_prices.json') as f:
    data = json.load(f)

candidates = [x for x in data['low'] if 100 <= x['price'] <= 130]
print(f"价格100-130: {len(candidates)}只", file=sys.stderr)

results = []
for i, cb in enumerate(candidates):
    name = cb['name']
    kw = name.replace('转债','').replace('转2','').replace('转02','').replace('转03','')
    stock_code, stock_name = search_stock(kw)
    if not stock_code:
        print(f"[{i+1}/{len(candidates)}] {name} -> 找不到正股", file=sys.stderr)
        continue
    trend = get_trend(stock_code)
    if not trend:
        print(f"[{i+1}/{len(candidates)}] {name} -> {stock_name}({stock_code}) 无K线", file=sys.stderr)
        continue
    results.append({
        'cb_code': cb['code'], 'cb_name': name, 'cb_price': cb['price'],
        'stock_code': stock_code, 'stock_name': stock_name, **trend,
    })
    print(f"[{i+1}/{len(candidates)}] {name} {cb['price']:.0f}元 -> {stock_name}({stock_code}) {trend['trend']} {trend['close']}", file=sys.stderr)

results.sort(key=lambda x: (-x['score'], x['cb_price']))
print(json.dumps(results, ensure_ascii=False))
