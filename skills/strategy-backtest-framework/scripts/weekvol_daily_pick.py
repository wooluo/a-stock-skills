#!/usr/bin/env python3
"""
周量增>99%+换手排序 — 每日选股脚本（冠军策略T1）
===================================================
回测: +131%/年化85%/回撤26%/夏普1.55/Calmar3.30

选股规则:
  - 20日涨<10%, 5日涨<8%
  - 非ST, 上市>92天
  - 周成交量增长率>99%
  - 换手率<20%, 按换手率从大到小排序
  - 股价3-90元
  - 当日涨幅0~3.5%
  - 量比>0.8
  - 流通市值<300亿

交易规则:
  - 明日开盘买入Top2, 各50%仓位
  - 止盈: ≥10%后回落1%卖出
  - 止损: ≤-3%卖出
  - 持股: 最多2天

用法: cd ~/oddindicators && env -u http_proxy -u https_proxy python3 scripts/weekvol_daily_pick.py
"""

import json, os, glob, sys
from datetime import datetime

KLINE_DIR = os.path.expanduser('~/oddindicators/data/klines_cache')
FUND_DIR  = os.path.expanduser('~/oddindicators/data/fundamentals_cache')

def load_kl(c):
    p = f'{KLINE_DIR}/{c}.json'
    if not os.path.exists(p): return None
    with open(p) as f: d = json.load(f)
    return d if isinstance(d, list) else d.get('klines', [])

def main():
    # 基本面
    funds, names = {}, {}
    for fp in glob.glob(f'{FUND_DIR}/*.json'):
        with open(fp) as f: d = json.load(f)
        c = d.get('code', '')
        if c: funds[c] = d; names[c] = d.get('name', '')

    # 找最新交易日(用000001或第一个可用)
    sample = None
    for test_code in ['000001', '000002', '600000']:
        sample = load_kl(test_code)
        if sample: break
    if not sample:
        print("无法加载K线数据"); return
    latest_date = sample[-1]['date']

    print(f"选股日期: {latest_date}")
    print(f"扫描中...\n")

    cands = []
    for code, fund in funds.items():
        name = names.get(code, '')
        if 'ST' in name.upper(): continue

        klines = load_kl(code)
        if not klines or len(klines) < 92: continue

        # 找最新日K线
        idx = None
        for i in range(len(klines)-1, max(len(klines)-10, -1), -1):
            if klines[i]['date'] == latest_date:
                idx = i; break
        if idx is None: continue

        k = klines[idx]
        close, vol = k['close'], k['volume']
        if close <= 0 or vol <= 0: continue
        if close <= 3 or close > 90: continue

        prev = klines[idx-1]
        pc = prev['close']
        if pc <= 0: continue
        chg = (close - pc) / pc * 100
        if chg <= 0 or chg >= 3.5: continue

        # 量比
        avg5 = sum(klines[idx-i]['volume'] for i in range(1,6)) / 5
        vr = vol / avg5 if avg5 > 0 else 0
        if vr < 0.8: continue

        # 5日涨<8%
        if idx >= 5:
            chg5 = (close - klines[idx-5]['close']) / klines[idx-5]['close'] * 100
            if chg5 >= 8: continue
        else: continue

        # 20日涨<10%
        if idx >= 20:
            chg20 = (close - klines[idx-20]['close']) / klines[idx-20]['close'] * 100
            if chg20 >= 10: continue
        else: continue

        # 流通市值<300亿
        cmv = fund.get('circ_mv', 0)
        if cmv <= 0 or cmv >= 300: continue

        # 换手率<20%
        shares = cmv * 1e8 / close
        turnover = vol / shares * 100 if shares > 0 else 0
        if turnover >= 20: continue

        # 周成交量增长率>99%
        tw = sum(klines[idx-i]['volume'] for i in range(5)) / 5
        lw = sum(klines[idx-i]['volume'] for i in range(5,10)) / 5
        wvg = (tw/lw - 1) * 100 if lw > 0 else 0
        if wvg <= 99: continue

        cands.append({
            'code': code, 'name': name, 'close': close,
            'chg': chg, 'vr': vr, 'turnover': turnover,
            'wvg': wvg, 'cmv': cmv, 'chg5': chg5, 'chg20': chg20,
        })

    # 按换手率排序
    cands.sort(key=lambda x: x['turnover'], reverse=True)

    # 输出
    print(f"📊 周量增>99%+换手排序 选股结果")
    print(f"选股日期: {latest_date}")
    print(f"候选总数: {len(cands)} 只")
    print(f"{'='*70}")

    if not cands:
        print("今日无候选股票")
        return

    top = cands[:10]
    print(f"\nTop {len(top)} 候选:")
    print(f"{'代码':<8} {'名称':<10} {'现价':>6} {'涨幅':>6} {'换手':>6} {'量比':>5} {'周量增':>7} {'5日涨':>6} {'20日涨':>7} {'流通市值':>8}")
    print(f"{'─'*70}")
    for c in top:
        print(f"{c['code']:<8} {c['name']:<10} {c['close']:>6.2f} {c['chg']:>+5.1f}% {c['turnover']:>5.1f}% {c['vr']:>5.1f} {c['wvg']:>+6.0f}% {c['chg5']:>+5.1f}% {c['chg20']:>+6.1f}% {c['cmv']:>7.1f}亿")

    print(f"\n💡 操作建议:")
    print(f"  买入: 明日开盘买入Top 2")
    print(f"  止盈: 涨≥10%后回落1%卖出")
    print(f"  止损: 亏≥3%卖出")
    print(f"  持股: 最多2天")
    print(f"  仓位: 满仓2只, 各50%")

    # 保存结果
    out = {
        'date': latest_date,
        'strategy': '周量增>99%+换手排序',
        'count': len(cands),
        'top': top,
        'params': {
            'tp_trigger': '10%', 'trailing_stop': '1%',
            'stop_loss': '-3%', 'hold_days': 2, 'max_hold': 2,
        }
    }
    out_path = os.path.expanduser('~/.hermes/cron/weekvol_picks.json')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n已保存: {out_path}")

if __name__ == '__main__':
    main()
