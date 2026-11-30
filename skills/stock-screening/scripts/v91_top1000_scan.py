#!/usr/bin/env python3
"""
V9.1 扫描器 — 仅扫描市值前1000只（用户铁律）

用法：
  cd ~/oddindicators && python3 ~/.hermes/skills/dogfood/stock-screening/scripts/v91_top1000_scan.py

流程：
  1. 新浪排行API拉取A股总市值前1000名单（sort=mktcap&asc=0）
  2. 本地K线缓存中对这1000只跑V9.1评分
  3. 输出TOP25候选

依赖：纯stdlib（无pandas），K线缓存目录 ~/oddindicators/data/klines_cache/

⚠️ 东方财富 push2 API的IPv6连接不稳定（RemoteDisconnected），不可用于拉市值排名。
   新浪排行API sort=mktcap&asc=0 稳定可靠。
"""
import json, os, math, urllib.request, time

cache_dir = os.path.expanduser('~/oddindicators/data/klines_cache')

# ── 量价字段兼容读取 ──
def get_vol(k):
    v = k.get('volume')
    if v and v > 0: return float(v)
    v = k.get('vol')
    if v and v > 0: return float(v) * 100
    return 0

def get_amount(k):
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

def fetch_top1000():
    """新浪排行API拉取总市值前1000只"""
    all_stocks = []
    for page in range(1, 11):
        url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
               f'Market_Center.getHQNodeData?page={page}&num=100&sort=mktcap&asc=0'
               f'&node=hs_a&symbol=&_s_r_a=sort')
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0',
                'Referer': 'https://finance.sina.com.cn'
            })
            resp = urllib.request.urlopen(req, timeout=10)
            items = json.loads(resp.read().decode('utf-8'))
            if not items:
                break
            for item in items:
                all_stocks.append({
                    'code': item.get('code', ''),
                    'name': item.get('name', ''),
                    'mktcap': item.get('mktcap', 0),  # 万元
                })
            print(f'  第{page}页: {len(items)}只, 累计{len(all_stocks)}只')
            time.sleep(0.3)
        except Exception as e:
            print(f'  第{page}页失败: {e}')
            break
    return all_stocks

def main():
    # ── 拉上证大盘 ──
    print("═══ 大盘判定 ═══")
    url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,30,qfq'
    try:
        resp = urllib.request.urlopen(url, timeout=10)
        data = json.loads(resp.read())
        sh_klines = data['data']['sh000001'].get('qfqday') or data['data']['sh000001'].get('day')
        sh_closes = [float(k[2]) for k in sh_klines[-10:]]
        sh_close = float(sh_klines[-1][2])
        ma10_val = sum(sh_closes) / 10
        ma5_val = sum(sh_closes[-5:]) / 5
        last_date = sh_klines[-1][0]
        print(f"  日期: {last_date}")
        print(f"  上证: {sh_close:.2f}  MA5: {ma5_val:.2f}  MA10: {ma10_val:.2f}")
        print(f"  {'✅ 可操作（MA10上方）' if sh_close > ma10_val else '⛔ 空头不开仓（MA10下方）'}")
    except Exception as e:
        print(f"  拉大盘失败: {e}")
        sh_close = ma10_val = 0

    # ── 拉取市值前1000 ──
    print("\n═══ 拉取市值前1000名单（新浪排行API）═══")
    top1000_list = fetch_top1000()
    print(f"  共获取: {len(top1000_list)} 只")
    if top1000_list:
        s0 = top1000_list[0]
        s1 = top1000_list[-1]
        print(f"  第1名: {s0['name']}({s0['code']}) 市值{s0['mktcap']/10000:.0f}亿")
        print(f"  第1000名: {s1['name']}({s1['code']}) 市值{s1['mktcap']/10000:.0f}亿")

    # ── V9.1扫描 ──
    print(f"\n═══ V9.1 扫描（仅市值前{len(top1000_list)}只）═══")
    name_map = {s['code']: s['name'] for s in top1000_list}
    top1000_codes = set(s['code'] for s in top1000_list)

    results = []
    skipped = {'no_cache': 0, 'vol_low': 0, 'overbought': 0, 'score_low': 0, 'data_err': 0, 'points': 0}
    scanned = 0

    for stock in top1000_list:
        code = stock['code']
        fname = os.path.join(cache_dir, f'{code}.json')
        if not os.path.exists(fname):
            skipped['no_cache'] += 1
            continue
        scanned += 1
        try:
            with open(fname) as f:
                d = json.load(f)
        except:
            skipped['data_err'] += 1
            continue
        klines = d.get('klines', [])
        if len(klines) < 20:
            skipped['points'] += 1
            continue
        name = stock['name']
        mcap_yi = stock['mktcap'] / 10000
        last = klines[-1]
        price = float(last['close'])
        cls = [float(k['close']) for k in klines[-21:]]

        amt_now = get_amount(last)
        prev_amts = [get_amount(k) for k in klines[-6:-1]]
        avg_amt = sum(prev_amts) / len(prev_amts) if prev_amts else 0
        vol_ratio = (amt_now / avg_amt) if avg_amt > 0 else 0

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

        # V9.1 评分
        score = 0
        if above_ma10:
            score += 20
            ma10_5ago = sum(cls[-15:-5]) / 10
            ms = (ma10_price - ma10_5ago) / ma10_5ago if ma10_5ago else 0
            score += 20 if ms > 0.01 else (10 if ms > 0 else 5)
        elif vol_ratio > 1.5:
            score += 10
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
        if gain_5d > 0.15:
            skipped['overbought'] += 1; continue
        if rsi > 70:
            skipped['overbought'] += 1; continue
        if vol_ratio < 1.0:
            skipped['vol_low'] += 1; continue
        if score < 75 or score > 99:
            skipped['score_low'] += 1; continue

        results.append({
            'code': code, 'name': name, 'price': price, 'score': score,
            'rsi': round(rsi, 1), 'vol_ratio': round(vol_ratio, 2),
            'gain_5d': round(gain_5d*100, 1), 'above_ma10': above_ma10,
            'vol_pct': round(vol_pct*100, 1), 'mcap': mcap_yi,
        })

    print(f"  扫描: {scanned} 只 | 无缓存: {skipped['no_cache']}")
    print(f"  过滤: 量比<1.0={skipped['vol_low']}  超买={skipped['overbought']}  评分区间外={skipped['score_low']}")
    results.sort(key=lambda x: (-x['score'], -x['vol_ratio']))
    print(f"  命中: {len(results)} 只")

    status = '⛔ 空头不开仓' if sh_close < ma10_val else '🎯 可操作'
    print(f"\n{status} — V9.1 TOP25（市值前1000 | 数据截止{last_date}）")
    if results:
        print(f"{'评分':>4} {'代码':>8} {'名称':<10} {'现价':>7} {'RSI':>5} {'量比':>5} {'5日%':>5} {'波动%':>5} {'市值亿':>6} {'MA10':>4}")
        print("─" * 70)
        for r in results[:25]:
            m = '📈' if r['above_ma10'] else '⚠'
            print(f" {r['score']:>3} {r['code']:>8} {r['name']:<10} {r['price']:>7.2f} {r['rsi']:>5.1f} {r['vol_ratio']:>5.2f} {r['gain_5d']:>+5.1f} {r['vol_pct']:>5.1f} {r['mcap']:>6.0f} {m}")
    else:
        print("（无命中，全部被过滤）")

if __name__ == '__main__':
    main()
