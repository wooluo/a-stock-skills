#!/usr/bin/env python3
"""
V8.2 T+1+资金管理真实账户模拟回测模板
用法: cd ~/oddindicators/scripts && PYTHONPATH=. python3 -u this_script.py

⚠️ 与v82_month_backtest.py的区别：
- v82_month_backtest.py = 无约束T+0（每日TOP3独立， Fantasy数字）
- v82_realistic_backtest.py = T+1+资金管理（真实操作节奏）

关键约束：
1. T+1：选股日T选出→T+1日开盘买入→T+2日起才能卖出
2. 资金管理：初始资金×单只仓位比例，满仓后跳过新选股
3. 持仓追踪：逐日检查止盈/止损/到期
"""
import json, os, glob
import numpy as np

BASE_DIR = '~/oddindicators'
KLINE_DIR = os.path.join(BASE_DIR, 'data/klines_cache')

# ═══════ 策略参数（修改这里） ═══════
INITIAL_CAPITAL = 100000      # 初始资金
MAX_POSITION_RATIO = 0.33     # 单只仓位占初始资金比例
STOP_LOSS = -0.12             # 止损线
TAKE_PROFIT_TRIGGER = 0.04    # 止盈激活线
TRAILING_STOP = 0.01          # 回落幅度
MAX_HOLD_DAYS = 20            # 最大持仓天数
SCORE_MIN = 80                # 评分区间下限
SCORE_MAX = 89                # 评分区间上限
TOP_N = 3                     # 最多同时持仓数

# 回测区间
SIGNAL_START = '2025-05-07'
SIGNAL_END = '2025-06-04'

def load_all_klines():
    print('加载K线缓存...')
    klines = {}
    for f in glob.glob(os.path.join(KLINE_DIR, '*.json')):
        code = os.path.basename(f).replace('.json', '')
        try:
            with open(f) as fh:
                d = json.load(fh)
            kl = d.get('klines', [])
            if len(kl) >= 60:
                klines[code] = kl
        except:
            continue
    print(f'  加载 {len(klines)} 只')
    return klines

def find_date_idx(kl, target_date):
    """二分查找"""
    lo, hi = 0, len(kl) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        d = kl[mid]['date']
        if d == target_date: return mid
        elif d < target_date: lo = mid + 1
        else: hi = mid - 1
    return -1

def simple_score(kl, idx):
    """V8.2简化评分（独立计算，不依赖buy_scanner导入）"""
    if idx < 60: return None
    d = kl[idx]
    close, high, low, volume = d['close'], d['high'], d['low'], d['volume']

    avg_vol_5 = np.mean([kl[i]['volume'] for i in range(idx-5, idx)])
    if avg_vol_5 < 100: return None
    vol_ratio = volume / avg_vol_5
    if vol_ratio < 1.0: return None  # 量比硬过滤

    closes = [kl[i]['close'] for i in range(idx-59, idx+1)]
    ma20 = np.mean(closes[-20:])
    ma60 = np.mean(closes)

    # RSI(14)
    gains, losses = [], []
    for i in range(idx-13, idx+1):
        chg = kl[i]['close'] - kl[i-1]['close']
        gains.append(max(chg, 0)); losses.append(max(-chg, 0))
    avg_gain = np.mean(gains); avg_loss = np.mean(losses)
    rsi = 100 if avg_loss == 0 else 100 - 100/(1 + avg_gain/avg_loss)

    # KDJ简化
    low_9 = min(kl[i]['low'] for i in range(idx-8, idx+1))
    high_9 = max(kl[i]['high'] for i in range(idx-8, idx+1))
    rsv = (close-low_9)/(high_9-low_9)*100 if high_9 > low_9 else 50
    prev_low_9 = min(kl[i]['low'] for i in range(idx-9, idx))
    prev_high_9 = max(kl[i]['high'] for i in range(idx-9, idx))
    prev_rsv = (kl[idx-1]['close']-prev_low_9)/(prev_high_9-prev_low_9)*100 if prev_high_9>prev_low_9 else 50
    k_t = 2/3*50+1/3*rsv; k_y = 2/3*50+1/3*prev_rsv
    d_t = 2/3*50+1/3*k_t; d_y = 2/3*50+1/3*k_y
    j_t, j_y = 3*k_t-2*d_t, 3*k_y-2*d_y
    kdj_golden = j_t > j_y and j_y < 80

    amps = [(kl[i]['high']-kl[i]['low'])/kl[i]['close']*100 for i in range(idx-19, idx+1)]
    avg_amp = np.mean(amps)

    score = 0
    if 5 <= avg_amp <= 8: score += 10
    elif avg_amp > 8: score += 5
    if kdj_golden: score += 20
    if close > ma60: score += 15
    if vol_ratio >= 1.0: score += 10
    if close > ma20 and vol_ratio >= 1.5: score += 25
    if rsi < 30: score += 15
    elif 50 <= rsi <= 60: score += 10
    elif 40 <= rsi < 50: score -= 5
    elif rsi > 65: score -= 10
    if 2.0 <= vol_ratio <= 2.5: score += 10
    elif vol_ratio > 2.5: score -= 10

    has_signal = (score >= 50 and kdj_golden and close > ma60 and close > ma20 and vol_ratio >= 1.5) or \
                 (score >= 35 and kdj_golden and close > ma60) or \
                 (score >= 20 and kdj_golden)
    if not has_signal: return None
    return {'score': score, 'vol_ratio': vol_ratio, 'rsi': rsi, 'close': close}

def get_trading_dates(klines):
    all_dates = set()
    for kl in klines.values():
        for row in kl: all_dates.add(row['date'])
    return sorted(all_dates)

def run_backtest(klines):
    all_dates = get_trading_dates(klines)
    signal_dates = [d for d in all_dates if SIGNAL_START <= d <= SIGNAL_END]
    trade_dates = [d for d in all_dates if SIGNAL_START <= d <= '2025-07-15']
    print(f'选股日: {len(signal_dates)}天 ({signal_dates[0]} ~ {signal_dates[-1]})')

    cash = INITIAL_CAPITAL
    positions = []
    closed_trades = []
    daily_log = []
    per_stock = INITIAL_CAPITAL * MAX_POSITION_RATIO

    for si, sig_date in enumerate(signal_dates):
        sig_idx = trade_dates.index(sig_date) if sig_date in trade_dates else -1
        if sig_idx < 0 or sig_idx + 1 >= len(trade_dates): continue
        buy_date = trade_dates[sig_idx + 1]

        # 1. 检查持仓止盈止损
        new_pos = []
        for pos in positions:
            code = pos['code']
            if code not in klines:
                closed_trades.append({**pos, 'sell_date': buy_date, 'sell_price': pos['buy_price'],
                    'exit_reason': '数据缺失', 'profit_pct': 0, 'hold_days': pos['hold_days']+1})
                cash += pos['cost']
                continue
            kl = klines[code]
            di = find_date_idx(kl, buy_date)
            if di < 0:
                pos['hold_days'] += 1; new_pos.append(pos); continue

            pos['hold_days'] += 1
            high, low, close = kl[di]['high'], kl[di]['low'], kl[di]['close']
            if high > pos['peak']: pos['peak'] = high

            exited = False
            p_h = (high - pos['buy_price'])/pos['buy_price']
            p_l = (low - pos['buy_price'])/pos['buy_price']

            if p_l <= STOP_LOSS:
                sp = pos['buy_price']*(1+STOP_LOSS)
                pnl = (sp - pos['buy_price'])*pos['shares']
                cash += pos['cost'] + pnl
                closed_trades.append({**pos, 'sell_date': buy_date, 'sell_price': sp,
                    'exit_reason': '止损', 'profit_pct':(sp-pos['buy_price'])/pos['buy_price']*100,
                    'hold_days': pos['hold_days']})
                exited = True
            elif not pos['triggered']:
                if p_h >= TAKE_PROFIT_TRIGGER:
                    pos['triggered'] = True
                    if close <= pos['peak']*(1-TRAILING_STOP):
                        pnl = (close - pos['buy_price'])*pos['shares']
                        cash += pos['cost'] + pnl
                        closed_trades.append({**pos, 'sell_date': buy_date, 'sell_price': close,
                            'exit_reason': '止盈(激活日回落)', 'profit_pct':(close-pos['buy_price'])/pos['buy_price']*100,
                            'hold_days': pos['hold_days']})
                        exited = True
            else:
                if low <= pos['peak']*(1-TRAILING_STOP) or close <= pos['peak']*(1-TRAILING_STOP):
                    sp = min(close, pos['peak']*(1-TRAILING_STOP))
                    pnl = (sp - pos['buy_price'])*pos['shares']
                    cash += pos['cost'] + pnl
                    closed_trades.append({**pos, 'sell_date': buy_date, 'sell_price': sp,
                        'exit_reason': '止盈(回落)', 'profit_pct':(sp-pos['buy_price'])/pos['buy_price']*100,
                        'hold_days': pos['hold_days']})
                    exited = True
            if not exited and pos['hold_days'] >= MAX_HOLD_DAYS:
                pnl = (close - pos['buy_price'])*pos['shares']
                cash += pos['cost'] + pnl
                closed_trades.append({**pos, 'sell_date': buy_date, 'sell_price': close,
                    'exit_reason': '到期', 'profit_pct':(close-pos['buy_price'])/pos['buy_price']*100,
                    'hold_days': pos['hold_days']})
                exited = True
            if not exited: new_pos.append(pos)
        positions = new_pos

        # 2. 选股
        candidates = []
        for code, kl in klines.items():
            di = find_date_idx(kl, sig_date)
            if di < 0: continue
            r = simple_score(kl, di)
            if r and SCORE_MIN <= r['score'] <= SCORE_MAX:
                candidates.append({'code': code, 'score': r['score']})
        candidates.sort(key=lambda x: x['score'], reverse=True)
        top = candidates[:TOP_N]

        # 3. 买入（T+1：buy_date开盘价）
        slots = TOP_N - len(positions)
        bought = []
        if slots > 0:
            for pick in top[:slots]:
                if cash < per_stock * 0.9: break
                code = pick['code']
                if code in [p['code'] for p in positions]: continue
                if code not in klines: continue
                kl = klines[code]
                bi = find_date_idx(kl, buy_date)
                if bi < 0: continue
                bp = kl[bi]['open']
                if bp <= 0: continue
                shares = int(per_stock / bp / 100) * 100
                if shares <= 0: continue
                cost = shares * bp
                if cost > cash:
                    shares = int(cash/bp/100)*100; cost = shares*bp
                    if shares <= 0: continue
                cash -= cost
                positions.append({'code': code, 'buy_price': bp, 'buy_date': buy_date,
                    'shares': shares, 'cost': cost, 'peak': bp, 'triggered': False, 'hold_days': 0})
                bought.append({'code': code, 'score': pick['score'], 'buy_price': bp, 'cost': cost})

        daily_log.append({'sig_date': sig_date, 'buy_date': buy_date,
            'n_candidates': len(candidates), 'top': top, 'bought': bought,
            'cash': cash, 'n_positions': len(positions), 'skipped': slots <= 0})

    # 期末平仓
    for pos in positions:
        code = pos['code']
        sp = klines[code][-1]['close'] if code in klines else pos['buy_price']
        pnl = (sp - pos['buy_price'])*pos['shares']
        cash += pos['cost'] + pnl
        closed_trades.append({**pos, 'sell_date': '期末', 'sell_price': sp,
            'exit_reason': '期末平仓', 'profit_pct':(sp-pos['buy_price'])/pos['buy_price']*100,
            'hold_days': pos['hold_days']})

    return closed_trades, daily_log

def print_results(trades, daily):
    if not trades:
        print('无交易'); return
    print(f'\n{"="*90}\nV8.2 T+1+资金管理真实模拟\n{"="*90}')
    print(f'\n逐笔交易（{len(trades)}笔）：')
    print(f'{"#":>3} {"代码":>8} {"买入日":>12} {"卖出日":>12} {"买价":>8} {"卖价":>8} {"收益%":>8} {"天":>3} {"退出":>12}')
    print('-'*90)

    wins=losses=0; tp=0; holds=[]; reasons={}; mw=-999; ml=999
    for i,t in enumerate(trades):
        p=t['profit_pct']; h=t['hold_days']; r=t['exit_reason']
        m='✅' if p>0 else '❌'
        print(f'{i+1:>3} {t["code"]:>8} {t.get("buy_date",""):>12} {t.get("sell_date",""):>12} '
              f'{t["buy_price"]:>8.2f} {t["sell_price"]:>8.2f} {p:>+8.2f} {h:>3} {r:>12} {m}')
        if p>0: wins+=1; mw=max(mw,p)
        else: losses+=1; ml=min(ml,p)
        tp+=p; holds.append(h); reasons[r]=reasons.get(r,0)+1

    n=len(trades)
    gp=sum(t['profit_pct'] for t in trades if t['profit_pct']>0)
    gl=abs(sum(t['profit_pct'] for t in trades if t['profit_pct']<0))
    pf=gp/gl if gl>0 else 999

    print(f'\n===== 汇总 =====')
    print(f'交易笔数: {n}  胜率: {wins/n*100:.1f}%  均收: {tp/n:+.2f}%  盈利因子: {pf:.2f}')
    print(f'最大盈: {mw:+.2f}%  最大亏: {ml:+.2f}%  均持: {np.mean(holds):.1f}天')
    print(f'退出: {reasons}')

    print(f'\n===== 每日操作 =====')
    skip_days = sum(1 for d in daily if d['skipped'])
    print(f'总选股日: {len(daily)}  跳过(满仓): {skip_days} ({skip_days/len(daily)*100:.0f}%)')
    for d in daily:
        sk = '⚠️满仓跳过' if d['skipped'] else ''
        bought = ', '.join(f'{b["code"]}@{b["buy_price"]:.2f}' for b in d['bought']) or '—'
        print(f'{d["sig_date"]}→买{d["buy_date"]} | 候选{d["n_candidates"]:>3} | 买: {bought} | 持{d["n_positions"]} | ¥{d["cash"]:,.0f} {sk}')

    total_pnl = sum((t['sell_price']-t['buy_price'])*t['shares'] for t in trades)
    print(f'\n===== 资金 =====')
    print(f'初始: ¥{INITIAL_CAPITAL:,.0f}  总盈亏: ¥{total_pnl:,.0f}  期末: ¥{INITIAL_CAPITAL+total_pnl:,.0f}  收益率: {total_pnl/INITIAL_CAPITAL*100:+.2f}%')

if __name__ == '__main__':
    klines = load_all_klines()
    trades, daily = run_backtest(klines)
    print_results(trades, daily)
