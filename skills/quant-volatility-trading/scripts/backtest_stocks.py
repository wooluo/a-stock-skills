#!/usr/bin/env python3
"""
对指定股票列表做V8保守回测（含详细交易记录）
用法:
  python3 scripts/backtest_stocks.py --codes 002851,002456,002465
  python3 scripts/backtest_stocks.py --file data/retail_flee_screener.json
"""
import json, os, sys, argparse
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
KLINE_DIR = os.path.join(DATA_DIR, 'klines_cache')

# V8保守最优参数
STRATEGY = {
    'name': 'V8保守_TP25_TS10+6',
    'sl': {'low': 0.05, 'mid': 0.07, 'high': 0.11},
    'tp': 0.25,
    'ts_start': 0.10,
    'ts_drop': 0.06
}

def get_tier(code):
    tiers_file = os.path.join(DATA_DIR, 'stock_volatility_tiers.json')
    if not os.path.exists(tiers_file):
        return 'mid'
    with open(tiers_file) as f:
        tiers = json.load(f)
    for tier_name in ['high_volatility', 'mid_volatility', 'low_volatility']:
        codes = tiers.get(tier_name, {}).get('codes', [])
        if code in codes:
            return tier_name.split('_')[0]
    return 'mid'

def load_klines(code):
    f = os.path.join(KLINE_DIR, f'{code}.json')
    if not os.path.exists(f):
        return None, None
    with open(f) as fp:
        data = json.load(fp)
    name = data.get('name', code)
    klines = data.get('klines', data) if isinstance(data, dict) else data
    return name, klines

def backtest_stock(code, name=None):
    tier = get_tier(code)
    sl_pct = STRATEGY['sl'][tier]

    name, klines = load_klines(code)
    if not klines or len(klines) < 60:
        return None

    closes = [float(k['close'] if isinstance(k, dict) else k[4]) for k in klines]
    volumes = [float(k['volume'] if isinstance(k, dict) else k[5]) for k in klines]
    dates = [k['date'] if isinstance(k, dict) else k[0] for k in klines]

    # 波动率
    if len(closes) >= 20:
        ranges = []
        for i in range(-20, 0):
            h = float(klines[i]['high'] if isinstance(klines[i], dict) else klines[i][2])
            l = float(klines[i]['low'] if isinstance(klines[i], dict) else klines[i][3])
            c = float(closes[i])
            ranges.append((h - l) / c * 100 if c > 0 else 0)
        avg_range = sum(ranges) / len(ranges)
    else:
        avg_range = 0

    ma60 = sum(closes[-60:]) / 60
    above_ma60 = closes[-1] > ma60
    vol20 = sum(volumes[-20:]) / 20
    vol60 = sum(volumes[-60:]) / 60
    vr = vol20 / vol60 if vol60 > 0 else 0

    trades = []
    i = 60
    while i < len(closes) - 1:
        entry = closes[i]
        entry_date = dates[i]
        peak = entry
        ts_active = False

        for j in range(i + 1, len(closes)):
            price = closes[j]
            if price > peak:
                peak = price
            if (peak - entry) / entry >= STRATEGY['ts_start']:
                ts_active = True
            if price <= entry * (1 - sl_pct):
                ret = (price - entry) / entry * 100
                trades.append({'entry_date': entry_date, 'exit_date': dates[j],
                    'entry': round(entry, 2), 'exit': round(price, 2),
                    'return_pct': round(ret, 2), 'reason': '止损', 'hold_days': j - i})
                i = j + 1
                break
            elif price >= entry * (1 + STRATEGY['tp']):
                ret = (price - entry) / entry * 100
                trades.append({'entry_date': entry_date, 'exit_date': dates[j],
                    'entry': round(entry, 2), 'exit': round(price, 2),
                    'return_pct': round(ret, 2), 'reason': '止盈25%', 'hold_days': j - i})
                i = j + 1
                break
            elif ts_active and (peak - price) / peak >= STRATEGY['ts_drop']:
                ret = (price - entry) / entry * 100
                trades.append({'entry_date': entry_date, 'exit_date': dates[j],
                    'entry': round(entry, 2), 'exit': round(price, 2),
                    'return_pct': round(ret, 2), 'reason': '移动止盈', 'hold_days': j - i})
                i = j + 1
                break
        else:
            i += 1

    if not trades:
        return {'code': code, 'name': name, 'tier': tier,
            'avg_range': round(avg_range, 2), 'above_ma60': above_ma60,
            'volume_ratio': round(vr, 2), 'sl_pct': f"{sl_pct*100:.0f}%",
            'trades': 0, 'total_return_pct': 0, 'win_rate': 0, 'detail': '无交易信号'}

    total_ret = 1.0
    wins = 0
    total_win = 0
    total_loss = 0
    reasons = {}
    for t in trades:
        total_ret *= (1 + t['return_pct'] / 100)
        if t['return_pct'] > 0:
            wins += 1
            total_win += t['return_pct']
        else:
            total_loss += abs(t['return_pct'])
        r = t['reason']
        reasons[r] = reasons.get(r, 0) + 1

    wr = wins / len(trades) * 100
    avg_hold = sum(t['hold_days'] for t in trades) / len(trades)
    best_trade = max(trades, key=lambda x: x['return_pct'])
    worst_trade = min(trades, key=lambda x: x['return_pct'])

    return {
        'code': code, 'name': name, 'tier': tier,
        'avg_range': round(avg_range, 2), 'above_ma60': above_ma60,
        'volume_ratio': round(vr, 2), 'sl_pct': f"{sl_pct*100:.0f}%",
        'trades': len(trades), 'wins': wins,
        'total_return_pct': round((total_ret - 1) * 100, 1),
        'win_rate': round(wr, 1),
        'avg_hold_days': round(avg_hold, 1),
        'avg_win': round(total_win / max(wins, 1), 1),
        'avg_loss': round(total_loss / max(len(trades) - wins, 1), 1),
        'best_trade': best_trade, 'worst_trade': worst_trade,
        'reasons': reasons, 'recent_trades': trades[-5:]
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--codes', required=True, help='逗号分隔的股票代码')
    parser.add_argument('--file', help='盘感筛选JSON文件路径（自动提取codes）')
    args = parser.parse_args()

    codes = []
    stock_names = {}
    if args.file:
        with open(args.file) as f:
            data = json.load(f)
        for s in data.get('stocks', []):
            codes.append(s['code'])
            stock_names[s['code']] = s['name']
    elif args.codes:
        codes = [c.strip() for c in args.codes.split(',')]

    print(f"📊 V8保守回测（SL5/7/11 TP25% TS10+6%）", flush=True)
    print(f"   股票数: {len(codes)}", flush=True)
    print("=" * 70, flush=True)

    results = []
    for code in codes:
        name = stock_names.get(code, '')
        r = backtest_stock(code, name)
        if r:
            results.append(r)
            tier_icon = '🔴' if r['tier'] == 'high' else ('🟡' if r['tier'] == 'mid' else '🟢')
            print(f"\n{tier_icon} {r['name']}({r['code']}) 波动率{r['avg_range']}% tier={r['tier']}", flush=True)
            print(f"   MA60: {'✅站上' if r['above_ma60'] else '❌跌破'} 量比:{r['volume_ratio']:.2f} 止损:{r['sl_pct']}", flush=True)
            if r['trades'] > 0:
                print(f"   📈 {r['trades']}笔 胜率{r['win_rate']}% 总收益{r['total_return_pct']:+.1f}%", flush=True)
                print(f"   均赢{r['avg_win']}% 均亏{r['avg_loss']}% 均持{r['avg_hold_days']}天", flush=True)
                print(f"   卖出: {r['reasons']}", flush=True)
                if r.get('recent_trades'):
                    print(f"   最近:", flush=True)
                    for t in r['recent_trades']:
                        print(f"     {t['entry_date']}→{t['exit_date']} {t['return_pct']:+.1f}%({t['reason']} {t['hold_days']}天)", flush=True)
            else:
                print(f"   ⚠️ {r.get('detail','无交易')}", flush=True)

    valid = [r for r in results if r['trades'] > 0]
    if valid:
        total = 1.0
        for r in valid:
            total *= (1 + r['total_return_pct'] / 100)
        avg_wr = sum(r['win_rate'] for r in valid) / len(valid)
        print(f"\n{'='*70}", flush=True)
        print(f"📋 汇总: {len(valid)}/{len(results)}只有交易", flush=True)
        print(f"   组合总收益: {(total-1)*100:+.1f}%", flush=True)
        print(f"   平均胜率: {avg_wr:.1f}%", flush=True)
        best = max(valid, key=lambda x:x['total_return_pct'])
        worst = min(valid, key=lambda x:x['total_return_pct'])
        print(f"   最佳: {best['name']}({best['total_return_pct']:+.1f}%)", flush=True)
        print(f"   最差: {worst['name']}({worst['total_return_pct']:+.1f}%)", flush=True)

    outfile = os.path.join(DATA_DIR, 'backtest_selected_stocks.json')
    with open(outfile, 'w') as f:
        json.dump({'strategy': STRATEGY['name'], 'generated_at': datetime.now().isoformat(),
                   'codes': codes, 'results': results}, f, ensure_ascii=False, indent=2)
    print(f"\n💾 已保存: {outfile}")

if __name__ == '__main__':
    main()
