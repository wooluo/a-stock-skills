#!/usr/bin/env python3
"""
AIDC策略B实时信号扫描器
扫描AIDC全池股票，输出买入/卖出信号 + 板块情绪汇总

用法: python3 aidc_signal_scanner.py [--min-mv 50] [--min-score 2]

数据依赖:
  ~/oddindicators/data/klines_cache/{code}.json       — 日K线
  ~/oddindicators/data/fundamentals_cache/{code}.json  — 基本面(市值)
  ~/oddindicators/data/sector_mapping.json              — 行业分类

输出:
  1. 四星买入信号（按市值排序）
  2. 各板块大市值买入TOP3
  3. 卖出信号（RSI≥70+连涨+破布林上轨等）
  4. 板块情绪汇总（买入/卖出比值）
"""

import json, statistics, argparse
from pathlib import Path
from collections import defaultdict

DATA_ROOT = Path.home() / "oddindicators" / "data"
KLINE_DIR = DATA_ROOT / "klines_cache"
FUND_DIR = DATA_ROOT / "fundamentals_cache"

# AIDC产业链映射
AIDC_SECTORS = {
    '上游-芯片': ['AI算力', '半导体'],
    '上游-光模块': ['元件', '光学光电子', '通信设备'],
    '上游-散热': ['其他电源设备Ⅱ', '家电零部件Ⅱ', '自动化设备'],
    '上游-服务器': ['计算机设备', '消费电子'],
    '中游-IDC/云': ['IT服务Ⅱ', '软件开发', '通信服务'],
    '下游-AI应用': ['数字媒体', '游戏Ⅱ', '网络安全'],
    '配套-绿电': ['电力', '光伏设备', '风电设备', '电池'],
    '配套-电网': ['电网设备', '电机Ⅱ', '特高压'],
}


def get_mv(code):
    """获取市值(亿元)"""
    fp = FUND_DIR / f"{code}.json"
    if not fp.exists():
        return 0
    with open(fp) as f:
        d = json.load(f)
    return d.get('total_mv', 0)


def load_sector_stocks():
    """加载板块→股票映射"""
    with open(DATA_ROOT / "sector_mapping.json") as f:
        data = json.load(f)
    sectors = data['sectors']
    cat_stocks = defaultdict(set)
    for cat_name, sec_names in AIDC_SECTORS.items():
        for sec_name in sec_names:
            if sec_name in sectors:
                cat_stocks[cat_name].update(sectors[sec_name].get('stocks', []))
    return cat_stocks


def calc_indicators(klines):
    """计算MA/ATR/RSI/布林/MACD/连跌/量比"""
    c = [k['close'] for k in klines]
    h = [k['high'] for k in klines]
    l = [k['low'] for k in klines]
    v = [k['volume'] for k in klines]
    n = len(c)

    ma = {}
    for p in [5, 10, 20, 60]:
        ma[p] = [None] * n
        for i in range(p - 1, n):
            ma[p][i] = sum(c[i - p + 1:i + 1]) / p

    atr = [None] * n
    for i in range(14, n):
        trs = []
        for j in range(i - 13, i + 1):
            tr = max(h[j] - l[j], abs(h[j] - c[j - 1]), abs(l[j] - c[j - 1]))
            trs.append(tr)
        atr[i] = sum(trs) / 14

    rsi = [None] * n
    for i in range(14, n):
        g, lo = [], []
        for j in range(i - 13, i + 1):
            d = c[j] - c[j - 1]
            g.append(max(0, d))
            lo.append(max(0, -d))
        ag, al = sum(g) / 14, sum(lo) / 14
        rsi[i] = 100 if al == 0 else 100 - 100 / (1 + ag / al)

    def ema_f(data, period):
        result = [None] * len(data)
        result[period - 1] = sum(data[:period]) / period
        k = 2 / (period + 1)
        for i in range(period, len(data)):
            if result[i - 1] is not None:
                result[i] = data[i] * k + result[i - 1] * (1 - k)
        return result

    boll_lower = [None] * n
    for i in range(19, n):
        m = sum(c[i - 19:i + 1]) / 20
        s = statistics.stdev(c[i - 19:i + 1])
        boll_lower[i] = m - 2 * s

    consec_drop = [0] * n
    for i in range(1, n):
        if c[i] < c[i - 1]:
            consec_drop[i] = consec_drop[i - 1] + 1
        else:
            consec_drop[i] = 0

    vr = [None] * n
    for i in range(20, n):
        avg = sum(v[i - 20:i]) / 20
        vr[i] = v[i] / avg if avg > 0 else 1

    return {
        'close': c, 'high': h, 'low': l, 'volume': v,
        'ma': ma, 'atr': atr, 'rsi': rsi, 'vr': vr,
        'boll_lower': boll_lower, 'consec_drop': consec_drop,
    }


def score_buy_signal(ind, i):
    """策略B买入评分（0-4分，≥2分触发）"""
    n = len(ind['close'])
    price = ind['close'][i]
    ma60 = ind['ma'][60][i]
    rsi_val = ind['rsi'][i]
    bl = ind['boll_lower'][i]
    cd = ind['consec_drop'][i]
    prev5 = (price - ind['close'][i - 5]) / ind['close'][i - 5] * 100 if i >= 5 and ind['close'][i - 5] > 0 else 0

    score = 0
    sigs = []

    if rsi_val < 30:
        score += 1
        sigs.append(f'RSI超卖({rsi_val:.0f})')

    if ma60 and ma60 > 0 and price < ma60 * 0.90:
        score += 1
        sigs.append(f'低于MA60-{(1 - price / ma60) * 100:.0f}%')

    if bl is not None and price < bl:
        score += 1
        sigs.append('破布林下轨')

    if prev5 < -5 and cd >= 3:
        score += 1
        sigs.append(f'5日跌{prev5:.1f}%+连跌{cd}日')

    return score, sigs


def score_sell_signal(ind, i):
    """卖出信号评分（≥2条触发）"""
    n = len(ind['close'])
    price = ind['close'][i]
    ma10 = ind['ma'][10][i]
    rsi_val = ind['rsi'][i]
    prev5 = (price - ind['close'][i - 5]) / ind['close'][i - 5] * 100 if i >= 5 and ind['close'][i - 5] > 0 else 0

    reasons = []

    if rsi_val >= 70:
        reasons.append(f'RSI超买({rsi_val:.0f})')

    cr = 0
    for k in range(i, max(i - 10, 0), -1):
        if ind['close'][k] > ind['close'][k - 1]:
            cr += 1
        else:
            break
    if cr >= 3:
        reasons.append(f'连涨{cr}日')

    if ma10 and ma10 > 0 and price > ma10 * 1.05:
        reasons.append(f'>MA10+{(price / ma10 - 1) * 100:.0f}%')

    if prev5 > 15:
        reasons.append(f'5日涨{prev5:.0f}%')

    if n > 19:
        m20 = sum(ind['close'][i - 19:i + 1]) / 20
        s20 = statistics.stdev(ind['close'][i - 19:i + 1])
        if price > m20 + 2 * s20:
            reasons.append('破布林上轨')

    return reasons


def scan_all(min_mv=0, min_score=2):
    """主扫描函数"""
    cat_stocks = load_sector_stocks()
    buy_list = []
    sell_list = []
    scanned = 0
    date = ''

    for cat_name in AIDC_SECTORS:
        for code in cat_stocks[cat_name]:
            fp = KLINE_DIR / f"{code}.json"
            if not fp.exists():
                continue
            with open(fp) as f:
                d = json.load(f)
            klines = d.get('klines', d.get('data', []))
            if not isinstance(klines, list) or len(klines) < 120:
                continue

            name = d.get('name', code)
            mv = get_mv(code)
            ind = calc_indicators(klines)
            n = len(klines)
            i = n - 1

            price = ind['close'][i]
            ma10 = ind['ma'][10][i]
            ma20 = ind['ma'][20][i]
            ma60 = ind['ma'][60][i]
            rsi_val = ind['rsi'][i]
            atr_val = ind['atr'][i]
            vr_val = ind['vr'][i] if ind['vr'][i] else 1

            if any(x is None for x in [ma10, ma20, ma60, rsi_val]):
                continue

            scanned += 1
            date = klines[i].get('date', '')
            atp = atr_val / price * 100 if atr_val and price > 0 else 0

            # 买入评分
            b_score, sigs = score_buy_signal(ind, i)
            if b_score >= min_score:
                buy_list.append({
                    'code': code, 'name': name, 'cat': cat_name, 'price': price,
                    'date': date, 'score': b_score, 'sigs': sigs, 'rsi': rsi_val,
                    'atr_pct': atp, 'vr': vr_val, 'mv': mv,
                })

            # 卖出评分
            sell_reasons = score_sell_signal(ind, i)
            if len(sell_reasons) >= 2:
                prev5 = (price - ind['close'][i - 5]) / ind['close'][i - 5] * 100 if i >= 5 and ind['close'][i - 5] > 0 else 0
                sell_list.append({
                    'code': code, 'name': name, 'cat': cat_name, 'price': price,
                    'date': date, 'reasons': sell_reasons, 'rsi': rsi_val,
                    'prev5': prev5, 'mv': mv,
                })

    return buy_list, sell_list, scanned, date


def format_output(buy_list, sell_list, scanned, date, min_mv=0):
    """格式化输出"""
    lines = []
    lines.append(f"数据日期: {date} | 扫描{scanned}只AIDC股票")
    lines.append(f"买入信号: {len(buy_list)}只 | 卖出信号: {len(sell_list)}只")

    # 四星买入
    star4 = [s for s in buy_list if s['score'] >= 4 and s['mv'] >= min_mv]
    star4.sort(key=lambda x: -x['mv'])
    if star4:
        lines.append(f"\n{'=' * 85}")
        lines.append("  ★★★★ 四星买入信号（满足全部4条恐慌条件）")
        lines.append('=' * 85)
        for s in star4[:10]:
            sl = s['price'] * (1 - 3 * s['atr_pct'] / 100)
            lines.append(f"  {s['code']} {s['name']:<8} ¥{s['price']:<8.2f} 市值{s['mv']:.0f}亿 [{s['cat']}]")
            lines.append(f"    {' | '.join(s['sigs'])}")
            lines.append(f"    ATR{s['atr_pct']:.1f}% 量比{s['vr']:.1f}x 止损{sl:.2f}")

    # 各板块TOP3
    lines.append(f"\n{'=' * 85}")
    lines.append("  ★★★ 各板块买入信号 — 市值TOP3")
    lines.append('=' * 85)
    for cat in AIDC_SECTORS:
        cat_buys = [s for s in buy_list if s['cat'] == cat and s['mv'] >= max(50, min_mv)]
        cat_buys.sort(key=lambda x: -x['mv'])
        if not cat_buys:
            cat_buys = [s for s in buy_list if s['cat'] == cat and s['mv'] >= max(10, min_mv)]
            cat_buys.sort(key=lambda x: -x['mv'])
        lines.append(f"\n  [{cat}]")
        for s in cat_buys[:3]:
            sl = s['price'] * (1 - 3 * s['atr_pct'] / 100)
            lines.append(f"    {s['code']} {s['name']:<8} ¥{s['price']:<8.2f} 市值{s['mv']:.0f}亿 {'★' * s['score']}")
            lines.append(f"      {' | '.join(s['sigs'])}")
            lines.append(f"      ATR{s['atr_pct']:.1f}% 量比{s['vr']:.1f}x 止损{sl:.2f}")

    # 卖出
    sell_big = [s for s in sell_list if s['mv'] >= max(100, min_mv)]
    sell_big.sort(key=lambda x: -x['rsi'])
    if sell_big:
        lines.append(f"\n{'=' * 85}")
        lines.append("  ▲▲ 卖出信号 — 市值>100亿（注意止盈/减仓）")
        lines.append('=' * 85)
        for s in sell_big[:20]:
            lines.append(f"  {s['code']} {s['name']:<8} ¥{s['price']:<8.2f} 市值{s['mv']:.0f}亿 [{s['cat']}]")
            lines.append(f"    {' | '.join(s['reasons'])}")

    # 板块情绪
    lines.append(f"\n{'=' * 85}")
    lines.append("  板块情绪汇总")
    lines.append('=' * 85)
    for cat in AIDC_SECTORS:
        nb = sum(1 for s in buy_list if s['cat'] == cat)
        ns = sum(1 for s in sell_list if s['cat'] == cat)
        ratio = nb / ns if ns > 0 else 999
        mood = '🔴恐慌超跌' if ratio > 5 else '🟠偏弱' if ratio > 2 else '🟡中性偏弱' if ratio > 1 else '🟢中性偏强' if ratio > 0.5 else '🔥过热'
        lines.append(f"  {cat:<14} 买入{nb:>4} vs 卖出{ns:>3} (比值{ratio:.1f}x) {mood}")

    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='AIDC策略B实时信号扫描器')
    parser.add_argument('--min-mv', type=float, default=0, help='最低市值过滤(亿元)')
    parser.add_argument('--min-score', type=int, default=2, help='最低买入评分(1-4)')
    args = parser.parse_args()

    buy_list, sell_list, scanned, date = scan_all(min_mv=args.min_mv, min_score=args.min_score)
    print(format_output(buy_list, sell_list, scanned, date, min_mv=args.min_mv))
