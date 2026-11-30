#!/usr/bin/env python3
"""V8.3 三月回测模板 — 大盘过滤+超买过滤+80-89甜点区+T+1+资金管理
严格执行: 最多2仓 / 每天买1只 / 次日开盘买入 / 止盈+4%激活回落1% / 止损-12% / 最长持20天

三节点适配: 自动检测BASE_DIR，输出uname.nodename用于结果对比
依赖: ~/oddindicators/data/klines_cache/ + stock_volatility_tiers.json
"""
import json, os, sys
from datetime import datetime, timedelta
from collections import defaultdict

# ====== 路径(自动适配三节点) ======
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
if not os.path.exists(os.path.join(BASE_DIR, 'data')):
    for p in ['/root/oddindicators', '/opt/stock/oddindicators', '~/oddindicators']:
        if os.path.exists(os.path.join(p, 'data')):
            BASE_DIR = p
            break
KLINE_DIR = os.path.join(BASE_DIR, 'data', 'klines_cache')
VOL_FILE = os.path.join(BASE_DIR, 'data', 'stock_volatility_tiers.json')

# ====== V8.3 参数 ======
MARKET_MA_SHORT = 5
MARKET_MA_LONG = 10
OVERBOUGHT_5D_GAIN = 0.15
OVERBOUGHT_RSI = 70
SCORE_MIN = 80
SCORE_MAX = 89
TOP_N = 2
MAX_POSITIONS = 2
STOP_LOSS_PCT = -0.12
TAKE_PROFIT_TRIGGER = 0.04
TRAILING_STOP_PCT = 0.01
MAX_HOLD_DAYS = 20
INITIAL_CAPITAL = 500000
POSITION_RATIO = 0.45
VOL_RATIO_HARD_MIN = 1.0

# ====== 技术指标 ======
def calc_ma(closes, period):
    if len(closes) < period: return None
    return sum(closes[-period:]) / period

def get_volume(k):
    return k.get('volume', k.get('vol', 0))

def calc_kdj(klines, idx, period=9):
    if idx < period: return (50, 50, 50)
    K, D = 50.0, 50.0
    for j in range(max(0, idx - period * 3), idx + 1):
        start = max(0, j - period + 1)
        highs = [klines[k]['high'] for k in range(start, j + 1)]
        lows = [klines[k]['low'] for k in range(start, j + 1)]
        hh, ll = max(highs), min(lows)
        c = klines[j]['close']
        rsv = (c - ll) / (hh - ll) * 100 if hh != ll else 50
        K = 2/3 * K + 1/3 * rsv
        D = 2/3 * D + 1/3 * K
    J = 3 * K - 2 * D
    return (K, D, J)

def calc_rsi(klines, idx, period=14):
    if idx < period: return 50.0
    gains = losses = 0
    for j in range(idx - period + 1, idx + 1):
        diff = klines[j]['close'] - klines[j-1]['close']
        if diff > 0: gains += diff
        else: losses += abs(diff)
    avg_gain = gains / period
    avg_loss = losses / period
    if avg_loss == 0: return 100.0
    return 100 - 100 / (1 + avg_gain / avg_loss)

def calc_vol_ratio(klines, idx, lookback=5):
    if idx < lookback + 1: return 1.0
    cur_vol = get_volume(klines[idx])
    avg_vol = sum(get_volume(klines[k]) for k in range(idx - lookback, idx)) / lookback
    return cur_vol / avg_vol if avg_vol > 0 else 1.0

def detect_kdj_cross(klines, idx_end, window=5):
    for j in range(max(1, idx_end - window + 1), idx_end + 1):
        k, d, _ = calc_kdj(klines, j)
        pk, pd, _ = calc_kdj(klines, j - 1)
        if pk <= pd and k > d: return True
    return False

def detect_ma_break(klines, idx_end, ma_period=20):
    if idx_end < ma_period + 1: return False
    for j in range(max(ma_period, idx_end - 4), idx_end + 1):
        closes = [klines[k]['close'] for k in range(j - ma_period + 1, j + 1)]
        ma_val = sum(closes) / ma_period
        prev_close = klines[j-1]['close']
        cur_close = klines[j]['close']
        cur_vol = get_volume(klines[j])
        avg_vol = sum(get_volume(klines[k]) for k in range(max(0, j-5), j)) / min(5, j)
        if prev_close <= ma_val and cur_close > ma_val and avg_vol > 0 and cur_vol > avg_vol * 1.5:
            return True
    return False

# ====== 打分(可复制修改) ======
def score_stock(klines, idx, amp):
    """V8.3评分逻辑 — 修改此函数适配不同策略"""
    if idx < 60 or idx >= len(klines): return None
    price = klines[idx]['close']
    closes = [k['close'] for k in klines[:idx+1]]
    ma60 = calc_ma(closes, 60)
    ma20 = calc_ma(closes, 20)
    if not ma60 or not ma20: return None
    above_ma60 = price > ma60
    kdj_cross = detect_kdj_cross(klines, idx, 5)
    _, _, j_val = calc_kdj(klines, idx)
    vol_ratio = calc_vol_ratio(klines, idx)
    rsi = calc_rsi(klines, idx)
    vol_break = detect_ma_break(klines, idx, 20)

    if vol_ratio < VOL_RATIO_HARD_MIN: return None
    if idx >= 5:
        gain_5d = (price - klines[idx-5]['close']) / klines[idx-5]['close']
        if gain_5d > OVERBOUGHT_5D_GAIN: return None
    if rsi > OVERBOUGHT_RSI: return None
    if not kdj_cross: return None

    signal_score = 0
    if 0.05 <= amp <= 0.08: signal_score += 10
    elif amp > 0.08: signal_score += 5
    if kdj_cross and j_val < 80: signal_score += 20
    elif kdj_cross: signal_score += 10
    if above_ma60: signal_score += 15
    if vol_ratio >= 1.0: signal_score += 10
    if vol_break: signal_score += 25
    if rsi < 30: signal_score += 15
    elif 50 <= rsi < 60: signal_score += 10
    elif 40 <= rsi < 50: signal_score -= 5
    elif rsi > 65: signal_score -= 10
    if 2.0 <= vol_ratio <= 2.5: signal_score += 10
    elif vol_ratio > 2.5: signal_score -= 10

    return {'score': signal_score, 'rsi': rsi, 'vol_ratio': vol_ratio, 'price': price}

# ====== 大盘裁判 ======
def judge_market(sh_klines, idx):
    if idx < 10: return True, None, None, None, '数据不足'
    closes = [k['close'] for k in sh_klines[:idx+1]]
    last = closes[-1]
    ma5 = calc_ma(closes, 5)
    ma10 = calc_ma(closes, 10)
    if not ma5 or not ma10: return True, last, None, None, '数据不足'
    above_ma5 = last > ma5
    above_ma10 = last > ma10
    if not above_ma5 and not above_ma10:
        return False, last, ma5, ma10, '空头'
    elif above_ma5 and above_ma10:
        return True, last, ma5, ma10, '多头'
    else:
        return True, last, ma5, ma10, '震荡'

# ====== 回测引擎(见完整脚本) ======
# 详细实现见 ~/oddindicators/scripts/v83_backtest_3m.py

if __name__ == '__main__':
    print(f"这是模板文件。完整回测脚本在: {BASE_DIR}/scripts/v83_backtest_3m.py")
    print(f"节点: {os.uname().nodename}")
    print("复制并修改score_stock()函数适配不同策略")
