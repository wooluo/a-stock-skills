#!/usr/bin/env python3
"""持仓全面分析模板 - 实时行情+K线+技术面+V7.1信号+评级
用法: 修改POSITIONS列表为当前持仓，python3 comprehensive_analysis.py
数据源: 腾讯实时行情API + 腾讯前复权K线API (fallback链最稳定)
"""
import json, sys, os, time, subprocess
from datetime import datetime

# === 修改此处为当前持仓 ===
POSITIONS = [
    # {"code": "600519", "name": "贵州茅台", "shares": 100, "cost": 1800.00},
]

TOTAL_ASSET = 635000  # 总资产(含现金)，用于算仓位占比

def get_quote(code):
    """腾讯实时行情(GBK编码处理)"""
    prefix = 'sh' if code.startswith(('6','9')) else 'sz'
    try:
        r = subprocess.run(
            ['curl', '-s', '--max-time', '10', f'http://qt.gtimg.cn/q={prefix}{code}'],
            capture_output=True, timeout=15
        )
        # 关键: 腾讯返回GBK，capture_output=True得到bytes，必须显式解码
        # 先用latin1无损读取bytes，再用gbk解码中文
        try:
            text = r.stdout.decode('gbk')
        except UnicodeDecodeError:
            text = r.stdout.decode('latin1')
        if '~' not in text:
            return None
        parts = text.split('~')
        if len(parts) < 50:
            return None
        def sf(s):
            try: return float(s)
            except: return 0
        return {
            'name': parts[1],
            'price': sf(parts[3]),
            'yest_close': sf(parts[4]),
            'change_pct': sf(parts[32]),
            'turnover': sf(parts[38]),
            'pe': sf(parts[47]),
            'total_mv': sf(parts[45]),  # 亿
        }
    except:
        return None

def get_klines(code, count=60):
    """腾讯前复权日K线"""
    prefix = 'sh' if code.startswith(('6','9')) else 'sz'
    try:
        r = subprocess.run(
            ['curl', '-s', '--max-time', '10',
             f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix}{code},day,,,{count},qfq'],
            capture_output=True, text=True, timeout=15
        )
        data = json.loads(r.stdout)
        key = prefix + code
        kdata = data.get('data', {}).get(key, {})
        raw = kdata.get('qfqday', kdata.get('day', []))
        return [{'date': r[0], 'open': float(r[1]), 'close': float(r[2]),
                 'high': float(r[3]), 'low': float(r[4]),
                 'volume': float(r[5]) if len(r) > 5 else 0} for r in raw]
    except:
        return []

def calc_ma(kl, p):
    return sum(k['close'] for k in kl[-p:]) / p if len(kl) >= p else None

def calc_avg_amp(kl, days=20):
    d = min(days, len(kl))
    amps = [(k['high']-k['low'])/k['close']*100 for k in kl[-d:] if k['close'] > 0]
    return sum(amps)/len(amps) if amps else 0

def calc_rsi(kl, period=14):
    if len(kl) < period+1: return None
    gains = [max(kl[i]['close']-kl[i-1]['close'], 0) for i in range(-period, 0)]
    losses = [max(-(kl[i]['close']-kl[i-1]['close']), 0) for i in range(-period, 0)]
    ag, al = sum(gains)/period, sum(losses)/period
    return 100 if al == 0 else 100 - 100/(1 + ag/al)

def vol_level(avg_amp):
    if avg_amp < 3: return '🟢低波动', 5
    elif avg_amp < 5: return '🟡中波动', 8
    else: return '🔴高波动', 12

def analyze(pos):
    code, name, cost, shares = pos['code'], pos['name'], pos['cost'], pos['shares']
    q = get_quote(code)
    if not q or q['price'] == 0:
        print(f"❌ {name}({code}) 行情获取失败\n")
        return None
    
    price = q['price']
    kl = get_klines(code, 60)
    ma5, ma10, ma20, ma60 = calc_ma(kl,5), calc_ma(kl,10), calc_ma(kl,20), calc_ma(kl,60)
    rsi = calc_rsi(kl)
    avg_amp = calc_avg_amp(kl)
    vl, sl = vol_level(avg_amp)
    
    # 趋势判断
    if ma5 and ma10 and ma20:
        if price > ma5 > ma10 > ma20: trend = "多头排列↗"
        elif price < ma5 < ma10 < ma20: trend = "空头排列↘"
        elif price > ma20: trend = "偏多→"
        else: trend = "偏空←"
    else: trend = "数据不足"
    
    # 量比
    vol_text = ""
    if len(kl) >= 5:
        avg5v = sum(k['volume'] for k in kl[-5:]) / 5
        if avg5v > 0:
            vr = kl[-1]['volume'] / avg5v
            vol_text = f"放量{vr:.1f}x" if vr>2 else f"温和放量{vr:.1f}x" if vr>1.3 else f"缩量{vr:.1f}x" if vr<0.5 else f"量能正常{vr:.1f}x"
    
    pnl = (price - cost) * shares
    pnl_pct = (price - cost) / cost * 100
    mv = price * shares
    weight = mv / TOTAL_ASSET * 100
    
    # V7.1信号检测
    signals = []
    if pnl_pct <= -sl:
        signals.append(f"🔴 触发{vl}止损-{sl}%！当前{pnl_pct:+.1f}%")
    if pnl_pct >= 12:
        signals.append(f"🟢 触发固定止盈+12%！当前{pnl_pct:+.1f}%")
    if pnl_pct >= 6 and kl:
        peak = max(k['high'] for k in kl)
        dd = (peak - price) / peak * 100
        if dd >= 6:
            signals.append(f"🟡 移动止盈！峰值{peak:.2f}回撤{dd:.1f}%")
    if ma20 and price < ma20:
        signals.append(f"⚠️ 破MA20：{price:.2f} < {ma20:.2f}")
    if rsi:
        if rsi > 80: signals.append(f"⚡ RSI超买{rsi:.0f}")
        elif rsi < 20: signals.append(f"💎 RSI超卖{rsi:.0f}")
    if weight > 25:
        signals.append(f"⚖️ 占比{weight:.1f}%过重(>25%)")
    
    # 输出
    print(f"{'='*50}")
    print(f"📊 {name} ({code})")
    print(f"{'='*50}")
    print(f"  💰 现价: ¥{price:.2f} ({q['change_pct']:+.2f}%)")
    print(f"  📦 持仓: {shares}股 @ ¥{cost:.2f} → 市值¥{mv:,.0f}")
    print(f"  📈 盈亏: ¥{pnl:+,.0f} ({pnl_pct:+.1f}%) | 占比{weight:.1f}%")
    print(f"  📊 PE: {q['pe']:.1f} | 换手: {q['turnover']:.2f}% | {vol_text}")
    print(f"  📉 MA5={ma5:.2f} MA10={ma10:.2f} MA20={ma20:.2f}" + (f" MA60={ma60:.2f}" if ma60 else ""))
    print(f"  趋势: {trend} | RSI: {rsi:.1f}" if rsi else f"  趋势: {trend}")
    print(f"  波动: {avg_amp:.1f}% → {vl}(SL={sl}%)")
    
    if signals:
        print(f"  🚨 信号:")
        for s in signals: print(f"    {s}")
    else:
        print(f"  ✅ 无触发信号")
    
    # 评级
    sc = 0
    comments = []
    if pnl_pct > 0: sc += 1
    if trend in ("多头排列↗","偏多→"): sc += 1; comments.append("趋势向好")
    if trend in ("空头排列↘","偏空←"): sc -= 1; comments.append("趋势偏弱")
    if rsi and rsi > 70: sc -= 1; comments.append("RSI偏高")
    if rsi and rsi < 30: sc += 1; comments.append("RSI低位")
    if weight > 25: sc -= 1; comments.append("仓位过重")
    rating = "🟢持有" if sc >= 2 else "🟡观望" if sc >= 0 else "🔴注意"
    print(f"  🎯 {rating} ({', '.join(comments) if comments else '中性'})")
    print()
    
    return {'name': name, 'pnl': pnl, 'mv': mv, 'signals': signals, 'rating': rating, 'weight': weight}

if __name__ == '__main__':
    print(f"📋 持仓全面分析 | {datetime.now().strftime('%Y-%m-%d %H:%M')} | V7.1(SL5/8/12 TP12% TS6+6%)")
    print()
    results = [r for pos in POSITIONS if (r := analyze(pos)) is not None or True]
    results = [r for r in results if r is not None]
    
    if results:
        total_mv = sum(r['mv'] for r in results)
        total_pnl = sum(r['pnl'] for r in results)
        print(f"{'='*50}")
        print(f"📊 总市值: ¥{total_mv:,.0f} | 总浮盈: ¥{total_pnl:+,.0f}")
        
        all_sig = [(r['name'], s) for r in results for s in r['signals']]
        if all_sig:
            print(f"\n🚨 信号汇总:")
            for n, s in all_sig: print(f"  • {n}: {s}")
        
        from collections import Counter
        print(f"\n📊 评级:")
        for rt, cnt in Counter(r['rating'] for r in results).most_common():
            print(f"  {rt}: {', '.join(r['name'] for r in results if r['rating']==rt)}")
