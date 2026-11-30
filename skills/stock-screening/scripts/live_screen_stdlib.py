#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盘感选股·盘中实时一键脚本（纯stdlib，2026-08-27实跑验证）

流程：季节风险 → 大盘裁判(腾讯指数K+新浪实时价) → 市值前1000白名单
      → 新浪涨幅排行(按code去重,拉到<1.8%止) → 初筛
      → 腾讯现拉90日K线(不依赖本地缓存) → L1评分(量比盘中时间校正) → 输出

用法：
  cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
    python3 ~/.hermes/skills/dogfood/stock-screening/scripts/live_screen_stdlib.py
结果：/tmp/live_screen_result.json（sweet/second + 大盘上下文，供回写
      ~/.hermes/cron/recommendations_latest.json 交15:35回测cron）

实跑锚点（2026-08-27 10:35）：上证3918空头(V9.1价<MA10)、验真杀窗口、
白名单剔202只、排行886只、初筛60只、甜点0只/次优12只。

设计要点（全部为实跑踩坑）：
  1. 本地K线缓存可能陈旧（当日发现停在6个交易日前）→ 全部腾讯现拉含今日盘中bar
  2. 新浪排行 page=0/page=1 数据重叠 → seen_codes 去重（循环前初始化！）
  3. 新浪HQNodeData PE字段名是 per（pe键恒为0）
  4. 量比时间校正：早盘必须线性 t-570；9:30~13:00一律当120分钟会低估约1.85倍
"""
import urllib.request, json, time
from datetime import datetime, date
import unicodedata

TODAY = datetime.now().strftime('%Y-%m-%d')
NOW = datetime.now()

def http_get(url, referer='https://finance.sina.com.cn', timeout=15, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                'Referer': referer,
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'})
            resp = urllib.request.urlopen(req, timeout=timeout)
            return resp.read()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(1.2)

def dw(s):  # 中文对齐显示宽
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s)

def pad(s, width):
    return s + ' ' * max(0, width - dw(s))

def get_seasonal_risk(today=None):
    """四季风险日历：钱荒节/业绩杀/验真杀/获利杀。None=安全"""
    if today is None:
        today = date.today()
    m, d = today.month, today.day
    if (m == 12 and d >= 15) or (m == 1 and d <= 5):
        return ("钱荒节", "禁止新建仓，非核心主线清仓")
    if m == 4 and d >= 15:
        return ("业绩杀", "禁止买入未披露财报的题材股")
    if m == 8 and d >= 15:
        return ("验真杀", "去弱留强，只留中报超预期龙头")
    if (m == 10 and d >= 25) or (m == 11 and d <= 10):
        return ("获利杀", "不博反弹，空仓等待")
    return None

seasonal = get_seasonal_risk()

# ═══ 1. 大盘裁判 ═══
raw = http_get('https://hq.sinajs.cn/list=sh000001').decode('gbk')
p = raw.split('"')[1].split(',')
sh_price = float(p[3]); sh_pre = float(p[2])
sh_chg = (sh_price / sh_pre - 1) * 100

def tx_kline(sym, days=90):
    """腾讯日K，key兼容 day/qfqday，返回 [date,open,close,high,low,vol]"""
    url = (f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?'
           f'param={sym},day,,,{days},')
    data = json.loads(http_get(url, referer='https://gu.qq.com/'))
    d = data['data'][sym]
    ks = d.get('day') or d.get('qfqday') or []
    out = []
    for k in ks:
        try:
            v5 = float(k[5]) if isinstance(k[5], (int, float, str)) else 0.0
            out.append([k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), v5])
        except Exception:
            continue
    return out

idx = tx_kline('sh000001', 90)
idx_closes = [k[2] for k in idx]
if idx and idx[-1][0] == TODAY:
    idx_closes = idx_closes[:-1] + [sh_price]  # 今日bar替换为实时价
def ma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None
i_ma5, i_ma10, i_ma20, i_ma60 = (ma(idx_closes, n) for n in (5, 10, 20, 60))
above = sum(1 for m in (i_ma5, i_ma10, i_ma20, i_ma60) if m and sh_price > m)
v91_ok = i_ma10 is not None and sh_price > i_ma10

print("══ 1.大盘裁判 ══")
print(f"上证 {sh_price:.2f} ({sh_chg:+.2f}%)  MA5={i_ma5:.0f} MA10={i_ma10:.0f} "
      f"MA20={i_ma20:.0f} MA60={i_ma60:.0f}")
print(f"V9.1: {'✅可操作(价>MA10)' if v91_ok else '❌空头(MA10下方)'} | "
      f"V3: {'✅' if above >= 3 else '❌'} 4MA上方{above}/4")
if seasonal:
    print(f"⚠️ 季节风险: 【{seasonal[0]}】{seasonal[1]}")
print(f"数据: 指数/个股K线均腾讯现拉(含今日{TODAY}盘中bar)，不依赖本地缓存")

# ═══ 2. 市值前1000白名单（用户铁律）══
print("\n══ 2.拉取市值前1000白名单 ══")
top1000 = set()
for page in range(1, 11):
    url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           f'Market_Center.getHQNodeData?page={page}&num=100&sort=mktcap&asc=0'
           f'&node=hs_a&symbol=&_s_r_a=sort')
    try:
        items = json.loads(http_get(url).decode('utf-8'))
    except Exception as e:
        print(f'  ⚠️ 白名单第{page}页失败: {e}'); continue
    if not items:
        break
    for it in items:
        top1000.add(it['code'])
    time.sleep(0.25)
print(f"白名单: {len(top1000)} 只")

# ═══ 3. 涨幅排行（去重！拉到<1.8%为止，最多10页）══
print("\n══ 3.拉涨幅排行+初筛 ══")
all_stocks = []
seen_codes = set()  # ⚠️ 必须循环前初始化；page0/page1有重叠
for page in range(0, 10):
    url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           f'Market_Center.getHQNodeData?page={page}&num=100&sort=changepercent&asc=0'
           f'&node=hs_a&symbol=&_s_r_a=sort')
    try:
        items = json.loads(http_get(url).decode('utf-8'))
    except Exception as e:
        print(f'  ⚠️ 排行第{page}页失败跳过: {e}'); continue
    if not items:
        break
    for it in items:
        if it['code'] not in seen_codes:
            all_stocks.append(it)
            seen_codes.add(it['code'])
    if float(items[-1]['changepercent']) < 1.8:
        break
    time.sleep(0.25)
print(f"排行拉取: {len(all_stocks)} 只(涨幅≥~1.8%覆盖)")

cands = []
skipped_top1000 = []
for s in all_stocks:
    try:
        chg = float(s['changepercent']); amt = float(s['amount'])
        nmc = float(s['nmc']) * 1e4; tov = float(s['turnoverratio'])
        code = s['code']; name = s['name']
    except Exception:
        continue
    if chg < 2 or chg > 9.5: continue
    if amt < 1e8: continue
    if nmc < 30e8 or nmc > 500e8: continue
    if tov < 2 or tov > 15: continue
    if code.startswith(('8', '4')): continue
    if 'ST' in name or '退' in name: continue
    if code not in top1000:
        skipped_top1000.append(f"{name}({code})")
        continue
    cands.append(s)
cands.sort(key=lambda x: -float(x['amount']))
dropped = cands[60:]
cands = cands[:60]
print(f"初筛通过: {len(cands)} 只(另{len(skipped_top1000)}只因市值1000外剔除, {len(dropped)}只额小降级)")

# ═══ 4. 盘中量比时间校正（⚠️ 正确公式）══
# A股 9:30-11:30 / 13:00-15:00；570=9:30 690=11:30 780=13:00 900=15:00
t = NOW.hour * 60 + NOW.minute
if t < 570:
    ELAPSED = 1
elif t <= 690:
    ELAPSED = t - 570                  # 早盘线性折算（老bug：当120导致VR低估~1.85x）
elif t < 780:
    ELAPSED = 120                      # 午休
else:
    ELAPSED = min(240, 120 + t - 780)  # 午后

def rsi14(closes):
    if len(closes) < 15: return None
    gains, losses = [], []
    for i in range(len(closes) - 14, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0)); losses.append(max(-d, 0))
    ag = sum(gains) / 14; al = sum(losses) / 14
    if al == 0: return 100.0
    return 100 - 100 / (1 + ag / al)

def score_stock(s):
    code = s['code']; name = s['name']
    sym = ('sh' if code.startswith(('6', '5'))
           else ('bj' if code.startswith(('8', '4')) else 'sz')) + code
    ks = tx_kline(sym, 90)
    if len(ks) < 25:
        return None
    # 今日bar缺失时用新浪行数据合成（量单位与腾讯日K同为手）
    if ks[-1][0] != TODAY:
        o = float(s.get('open') or 0); h = float(s.get('high') or 0)
        l = float(s.get('low') or 0); c = float(s['trade'])
        v = float(s.get('volume') or 0)
        ks.append([TODAY, o or c, c, h or c, l or c, v])
    closes = [k[2] for k in ks]
    price = float(s['trade'])
    closes[-1] = price
    vols = [k[5] for k in ks]
    avg5v = sum(vols[-6:-1]) / 5 if len(vols) >= 6 else None
    if not avg5v:
        return None
    vr = (vols[-1] / ELAPSED) / (avg5v / 240)
    r = rsi14(closes)
    g5 = (closes[-1] / closes[-6] - 1) * 100 if len(closes) >= 6 else None
    m5, m10, m60 = ma(closes, 5), ma(closes, 10), ma(closes, 60)
    ex_div = len(ks) >= 2 and ks[-1][1] < ks[-2][2] * 0.85  # 除权异常
    # L1评分（满分75）
    sc = 0
    if 1.5 <= vr <= 2.5: sc += 25; vr_tag = ''
    elif 1.2 <= vr < 1.5 or 2.5 < vr <= 3.0: sc += 20; vr_tag = '量比边缘' if vr > 2.5 else ''
    else: sc += 5; vr_tag = '⚠️暴量' if vr > 3 else '缩量'
    if r is None: sc += 10
    elif 40 <= r <= 60: sc += 25
    elif 60 < r <= 70 or 30 <= r < 40: sc += 20
    else: sc += 10
    if g5 is None: sc += 7
    elif g5 < 5: sc += 15
    elif g5 < 10: sc += 12
    elif g5 < 15: sc += 8
    else: sc += 3
    if price > m5 > m10: sc += 10
    elif price > m5: sc += 7
    else: sc += 3
    return dict(code=code, name=name, price=price, chg=float(s['changepercent']),
                vr=vr, rsi=r, g5=g5,
                pe_val=float(s.get('per') or 0),   # ⚠️ per不是pe
                amt=float(s['amount']) / 1e8, tov=float(s['turnoverratio']),
                nmc=float(s['nmc']) / 1e4, score=sc, vr_tag=vr_tag,
                ma60_ok=(m60 is not None and price > m60), ex_div=ex_div)

print(f"\n══ 4.逐股拉K线评分({len(cands)}只, 量比按{ELAPSED}分钟校正) ══")
results = []
for s in cands:
    try:
        r = score_stock(s)
        if r: results.append(r)
    except Exception as e:
        print(f"  ⚠️ {s['code']} 失败: {e}")
    time.sleep(0.15)
print(f"评分完成: {len(results)} 只")

results.sort(key=lambda x: -x['score'])
sweet = [r for r in results if r['score'] == 75]
second = [r for r in results if 65 <= r['score'] < 75]

# ═══ 5. 输出 ═══
hdr = f"{'代码':<8}{'名称':<10}{'现价':>7}{'涨幅':>7}{'量比':>6}{'RSI':>6}{'5日':>7}{'PE':>7}{'额(亿)':>7}{'MA60':>5}"
def fmt_row(r):
    return (f"{pad(r['code'],8)}{pad(r['name'],10)}{r['price']:>7.2f}{r['chg']:>+6.1f}%"
            f"{r['vr']:>5.1f}x{r['rsi'] or 0:>6.1f}{r['g5'] or 0:>+6.1f}%"
            f"{r['pe_val']:>7.1f}{r['amt']:>7.1f}{'✅' if r['ma60_ok'] else '✘':>5}")

print("\n" + "=" * 62)
print(f"盘感选股·盘中实时 {NOW.strftime('%m-%d %H:%M')} | 上证{sh_price:.0f} {sh_chg:+.2f}% "
      f"{'✅V9.1可操作' if v91_ok else '❌V9.1空头'}")
if seasonal:
    print(f"⚠️ 当前处于【{seasonal[0]}】风险期：{seasonal[1]}")
print("=" * 62)
print(f"\n★★★ L1=75 甜点区 ({len(sweet)}只)")
print(hdr); print("─" * 72)
for r in sweet[:15]:
    print(fmt_row(r) + (f"  {r['vr_tag']}" if r['vr_tag'] else '') + ('  ⚠️除权?' if r['ex_div'] else ''))
print(f"\n🥈 L1=65-74 次优区 ({len(second)}只)")
print(hdr); print("─" * 72)
for r in second[:15]:
    print(fmt_row(r) + (f"  {r['vr_tag']}" if r['vr_tag'] else '') + ('  ⚠️除权?' if r['ex_div'] else ''))

out = dict(date=TODAY, time=NOW.strftime('%H:%M'), sh_close=sh_price, sh_chg=sh_chg,
           v91_ok=v91_ok, seasonal=seasonal, elapsed_min=ELAPSED,
           sweet=sweet, second=second)
with open('/tmp/live_screen_result.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\n结果已存 /tmp/live_screen_result.json")
