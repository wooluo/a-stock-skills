#!/usr/bin/env python3
"""持仓卖出监控 - 实时检测止损/移动止盈/破MA20信号
输出卖出提醒，供cron定时调用
"""
import json, os, sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from astock import tencent_quote, kline

PORTFOLIO = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'portfolio.json')
STOP_LOSS = 0.05
TRAILING_START = 0.12
TRAILING_DRAWDOWN = 0.10
MA_SELL = 20

def load_portfolio():
    if not os.path.exists(PORTFOLIO):
        return None
    with open(PORTFOLIO) as f:
        return json.load(f)

def get_ma20(code):
    """获取MA20"""
    kl = kline(code, 'daily', 30)
    if not kl or len(kl) < 20:
        return None
    closes = [k['close'] for k in kl[-20:]]
    return sum(closes) / 20

def check(code, name, buy_price, shares):
    """检查单只股票卖出信号"""
    alerts = []
    
    # 获取实时价格
    q = tencent_quote(code)
    if not q or code not in q:
        return None
    info = q[code]
    price = info.get('price', 0)
    if price <= 0:
        return None
    
    pnl_pct = (price - buy_price) / buy_price
    
    # 1. 止损5%
    if pnl_pct <= -STOP_LOSS:
        alerts.append(f"🔴 止损线! {name}({code}) 浮亏{pnl_pct:.1%} 买入@{buy_price:.2f} 现价@{price:.2f} 亏{(price-buy_price)*shares:+,.0f}")
    
    # 2. 移动止盈
    if pnl_pct >= TRAILING_START:
        kl = kline(code, 'daily', 60)
        if kl:
            highs = [k['high'] for k in kl if k['close'] > 0]
            peak = max(highs) if highs else price
            peak_pct = (peak - buy_price) / buy_price
            drawdown = peak_pct - pnl_pct
            alerts.append(f"⚠️ 移动止盈区! {name}({code}) 浮盈{pnl_pct:+.1%}(峰值{peak_pct:+.1%} 回撤{drawdown:.1%}) 买入@{buy_price:.2f} 现价@{price:.2f}")
            if drawdown >= TRAILING_DRAWDOWN:
                alerts.append(f"🚨 止盈卖出! {name}({code}) 从峰值{peak:.2f}回落{drawdown:.1%}≥10%阈值! 现价@{price:.2f}")
    
    # 3. 破MA20
    ma20 = get_ma20(code)
    if ma20 and price < ma20:
        alerts.append(f"⚠️ 破MA20! {name}({code}) 现价@{price:.2f} < MA20@{ma20:.2f} 浮盈{pnl_pct:+.1%}")
    
    # 正常状态
    if not alerts:
        return {
            'code': code, 'name': name, 'price': price, 'buy_price': buy_price,
            'pnl_pct': pnl_pct, 'pnl': (price - buy_price) * shares,
            'shares': shares, 'status': 'hold',
            'text': f"✅ {name}({code}) @{price:.2f} 浮盈{pnl_pct:+.1%}({(price-buy_price)*shares:+,.0f})"
        }
    
    return {
        'code': code, 'name': name, 'price': price, 'buy_price': buy_price,
        'pnl_pct': pnl_pct, 'pnl': (price - buy_price) * shares,
        'shares': shares, 'status': 'alert',
        'text': '\n'.join(alerts)
    }

def main():
    pf = load_portfolio()
    if not pf:
        print("无持仓数据")
        return
    
    holdings = pf.get('positions', pf.get('holdings', []))
    if not holdings:
        print("空仓")
        return
    
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    print(f"🔔 卖出监控 {now}")
    print(f"{'─'*40}")
    
    alerts = []
    holds = []
    
    for h in holdings:
        code = str(h.get('code', '')).zfill(6)
        name = h.get('name', '')
        buy_price = float(h.get('cost', h.get('buy_price', 0)))
        shares = int(h.get('shares', 0))
        
        if not code or buy_price <= 0:
            continue
        
        result = check(code, name, buy_price, shares)
        if result:
            if result['status'] == 'alert':
                alerts.append(result)
            else:
                holds.append(result)
            print(result['text'])
    
    print(f"{'─'*40}")
    total_pnl = sum(r['pnl'] for r in alerts + holds)
    print(f"总浮盈: {total_pnl:+,.0f}")
    
    if alerts:
        print(f"\n🚨 需要{len(alerts)}只关注卖出信号!")
        for a in alerts:
            print(f"  → {a['name']}({a['code']}) @{a['price']:.2f}")

if __name__ == '__main__':
    main()
