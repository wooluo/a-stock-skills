#!/usr/bin/env python3
"""
顶级游资策略 v2.0 - 筛选脚本
加入大盘环境检查：上涨<3000只 → 空仓不出票
"""
import sys, json, os, time, re
sys.path.insert(0, '~/.local/lib/python3.12/site-packages')
from thsdk import THS

ths = THS()
r = ths.connect()
if not r.success: print("❌ THS失败"); sys.exit(1)
print("✅ THS连接成功", flush=True)

# ==========================================
# 大盘环境检查（铁律）
# ==========================================
print("〓 大盘环境检查...", flush=True)
resp_mkt = ths.wencai_nlp("沪深A股今日上涨家数")
market_up = None
if resp_mkt.success and resp_mkt.data:
    for k, v in resp_mkt.data[0].items():
        try:
            market_up = int(float(v))
            break
        except: continue

if market_up is None:
    # 本地统计兜底
    from collections import Counter
    up_count = 0
    for item in resp_mkt.data[:20]:
        for k, v in item.items():
            if '涨' in k and '跌' in k:
                parts = str(v).split('/') if '/' in str(v) else [str(v)]
                for p in parts:
                    try: up_count += int(''.join(filter(str.isdigit, p)))
                    except: pass
    market_up = up_count if up_count > 0 else None

if market_up is not None:
    print(f"  上涨家数: {market_up}")
    if market_up < 3000:
        print(f"\n{'='*60}")
        print(f"  ❌ 大盘上涨{market_up}家 < 3000")
        print(f"  严格空仓！今日不交易，等待大盘回暖。")
        print(f"{'='*60}")
        ths.disconnect()
        sys.exit(0)
    elif market_up < 3500:
        print(f"  ⚠️ 谨慎区(3000-3500) 仓位上限3份(30%)")
    elif market_up < 4000:
        print(f"  ✅ 正常区(3500-4000) 仓位上限7份(70%)")
    else:
        print(f"  🔥 活跃区(>4000) 仓位上限10份(满仓)")
else:
    print("  ⚠️ 无法获取大盘数据，默认按正常环境出票")
print()

def get_val(item, keys):
    """模糊匹配key"""
    for k, v in item.items():
        for key in keys:
            if key in k:
                try: return float(v)
                except: continue
    return None

def get_name(item):
    return item.get('股票简称', item.get('股票名称',''))

def get_code(item):
    c = item.get('股票代码','')
    return c.split('.')[0] if '.' in c else c

base = {}  # code -> info

# 模式一：长上影线
print("〓 模式一：长上影线", flush=True)
q1 = '非ST，上市天数>60，非北交所，A股，市值小于100亿，放量上影线排名前50，近20日振幅小于20%'
resp = ths.wencai_nlp(q1)
if resp.success and resp.data:
    print(f"  → {len(resp.data)}只", flush=True)
    for item in resp.data:
        code = get_code(item)
        name = get_name(item)
        shadow = get_val(item, ['上影线'])
        amp = abs(get_val(item, ['区间振幅']) or 0)
        vr = get_val(item, ['放量'])
        price = get_val(item, ['最新价'])
        chg = get_val(item, ['最新涨跌幅'])
        mv = get_val(item, ['总市值'])
        
        score = 0
        modes = ['长影线']
        if shadow and shadow > 3: score += 3
        elif shadow and shadow > 1.5: score += 2
        else: score += 1
        if amp and amp < 20: score += 2
        if vr and vr > 1.5: score += 1
        
        base[code] = {
            'name': name, 'price': price, 'chg': chg,
            'score': score, 'modes': modes,
            'shadow': shadow, 'amp': amp, 'mv': mv
        }
else:
    print(f"  → 失败或0只", flush=True)

# 模式二：一进二
print("〓 模式二：一进二", flush=True)
q2 = ('非ST，A股，市值小于100亿，15天内有涨停，'
      '最新价未跌破涨停当日开盘价，今日涨幅大于0小于5%，'
      '量比大于1.5，按换手率排序，前30只')
resp = ths.wencai_nlp(q2)
if resp.success and resp.data:
    print(f"  → {len(resp.data)}只", flush=True)
    for item in resp.data:
        code = get_code(item)
        name = get_name(item)
        price = get_val(item, ['最新价'])
        chg = get_val(item, ['最新涨跌幅'])
        if code in base:
            base[code]['modes'].append('一进二')
            base[code]['score'] += 2
        else:
            base[code] = {
                'name': name, 'price': price, 'chg': chg,
                'score': 2, 'modes': ['一进二']
            }
else:
    print(f"  → 0只", flush=True)

# 模式三：抗跌
print("〓 模式三：抗跌股", flush=True)
q3 = ('非ST，A股，市值小于100亿，15天内有涨停，'
      '近3日大盘下跌但个股上涨，按近3日涨幅排序，前30只')
resp = ths.wencai_nlp(q3)
if resp.success and resp.data:
    print(f"  → {len(resp.data)}只", flush=True)
    for item in resp.data:
        code = get_code(item)
        name = get_name(item)
        price = get_val(item, ['最新价'])
        chg = get_val(item, ['最新涨跌幅'])
        if code in base:
            base[code]['modes'].append('抗跌')
            base[code]['score'] += 3
        else:
            base[code] = {
                'name': name, 'price': price, 'chg': chg,
                'score': 3, 'modes': ['抗跌']
            }
else:
    print(f"  → 0只", flush=True)

ths.disconnect()

# 整理输出
scored = sorted(base.values(), key=lambda x: x['score'], reverse=True)
now = time.strftime('%m/%d %H:%M')

print(f"\n{'='*70}")
print(f"  顶级游资策略 v2.0  {now}")
print(f"{'='*70}")
print(f"  基础池: {len(scored)}只")
print(f"  模式一(长影线)+模式二(一进二)+模式三(抗跌)")
print(f"{'='*70}")

if not scored:
    print("\n  今日无候选")
else:
    # S级: 多模式+高评分
    s_items = [s for s in scored if s['score'] >= 6 or (s['score'] >= 4 and len(s.get('modes',[])) >= 2)]
    a_items = [s for s in scored if s not in s_items and s['score'] >= 3]
    b_items = [s for s in scored if s not in s_items and s not in a_items]
    
    if s_items:
        print(f"\n  ★★★ S级 重点关注 ★★★")
        for s in s_items[:8]:
            md = '+'.join(s['modes'])
            sh = f" 上影{s['shadow']:.1f}%" if s.get('shadow') else ''
            print(f"  🎯 {s['name']:<6s} ¥{s['price']:.2f}" if s['price'] else f"  🎯 {s['name']:<6s}",
                  end='')
            chg = f"{s['chg']:+.2f}%" if s['chg'] else ''
            print(f" {chg:>7s} [{md}]评分{s['score']}{sh}")
    
    if a_items:
        print(f"\n  ★★ A级 观察池")
        for s in a_items[:6]:
            md = '+'.join(s['modes'])
            print(f"  {s['name']:<6s} 评分{s['score']} [{md}]")
    
    if b_items:
        print(f"\n  ★ B级 备选池")
        for s in b_items[:5]:
            md = '+'.join(s['modes'])
            print(f"  {s['name']:<6s} 评分{s['score']} [{md}]")

# 时间窗口
h, m = int(time.strftime('%H')), int(time.strftime('%M'))
cur = h * 60 + m
print(f"\n── 买点提醒({time.strftime('%H:%M')}) ──")
if cur <= 10*60+40:
    print("🟢 早盘窗口(~10:40) — 冲高回踩均价线可买")
elif cur >= 14*60+40:
    print("🟢 尾盘窗口(14:40~) — 尾盘收阳可潜伏")
else:
    print("🟡 窗口关闭(10:40-14:40) — 只卖不买")

print(f"\n{'='*70}")
print(f"六斩提醒: 跌破涨停底价卖 | 不过均价线卖 | 放量滞涨1分钟卖")
