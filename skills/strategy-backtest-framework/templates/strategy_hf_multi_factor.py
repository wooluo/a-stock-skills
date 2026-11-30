"""
HF-Q2: 幻方量化风格多因子选股策略 回测模板
特征: 市场状态自适应 + 五因子评分 + 紧止损 + 短持
"""
import json, os, numpy as np
from datetime import datetime

BASE = os.path.expanduser("~/oddindicators")
KLINE_DIR = os.path.join(BASE, "data/klines_cache")
VOL_TIER = os.path.join(BASE, "data/stock_volatility_tiers.json")

# ========= 参数区（可调） =========
INITIAL_CASH = 20000
TP_ACTIVATE = 0.05      # +5%激活止盈
TRAIL_PCT = 0.015       # 回落1.5%出
SL = -0.10              # -10%止损
MAX_HOLD = 3            # 最长3天
SCORE_THRESHOLD = 80    # 评分门槛
MIN_VOL_RATIO = 1.2
MAX_5DAY_CHG = 0.12
MAX_RSI = 65
START, END = "2025-12-08", "2026-06-05"

# ========= 辅助函数 =========
def ma(kl, i, n):
    if i < n-1: return None
    return np.mean([kl[j]["close"] for j in range(i-n+1, i+1)])

def vr(kl, i):  # 量比
    if i < 5: return 1.0
    return kl[i]["volume"] / max(np.mean([kl[j]["volume"] for j in range(i-5, i)]), 1)

def rsi(kl, i, n=14):
    if i < n: return 50
    g = l = 0
    for j in range(i-n+1, i+1):
        d = kl[j]["close"] - kl[j-1]["close"]
        if d > 0: g += d
        else: l -= d
    return 100 - 100/(1+g/l) if l else 100

def kdj(kl, i):
    if i < 8: return 50, 50, 50
    lo = min(kl[j]["low"] for j in range(i-8, i+1))
    hi = max(kl[j]["high"] for j in range(i-8, i+1))
    if hi == lo: return 50, 50, 50
    rsv = (kl[i]["close"] - lo)/(hi-lo)*100
    k = 2/3*50 + 1/3*rsv; d = 2/3*50 + 1/3*k; j = 3*k - 2*d
    return k, d, j

def has_shadow(kl, i):
    b = abs(kl[i]["close"] - kl[i]["open"])
    u = kl[i]["high"] - max(kl[i]["close"], kl[i]["open"])
    return u > b*2 and b > 0

# ========= 市场状态检测 =========
def detect_regime(sh_kl, i):
    m5, m10 = ma(sh_kl, i, 5), ma(sh_kl, i, 10)
    if None in (m5, m10): return "oscillating", True
    c = sh_kl[i]["close"]
    if c > m5 > m10: return "bullish", True
    elif c < m5 < m10: return "bearish", False
    return "oscillating", True

# ========= 五因子评分 =========
def hf_score(kl, i, regime):
    k = kl[i]; sc = 0
    # ①量价共振(0-25)
    v = vr(kl, i); chg = (k["close"]-k["open"])/k["open"]*100
    if 1.5 <= v <= 2.5 and chg > 0: sc += 25
    elif 1.5 <= v <= 2.5: sc += 15 + (v-1.5)*10
    elif 1.2 <= v < 1.5 and chg > 0: sc += 12 + (v-1.2)*20
    elif v > 3.5: sc -= 10
    # ②趋势结构(0-25)
    for n in [5, 10, 20, 60]:
        m = ma(kl, i, n)
        if m and k["close"] > m: sc += 7 if n >= 20 else 4
    if i >= 5:
        s5 = (k["close"]-kl[i-5]["close"])/kl[i-5]["close"]
        if s5 > 0.02: sc += 3
        elif s5 < -0.03: sc -= 5
    # ③KDJ动量(0-20)
    kk, dd, jj = kdj(kl, i)
    if kk > dd and 20 < jj < 80: sc += 10
    rs = rsi(kl, i)
    if 40 <= rs <= 60: sc += 10
    elif rs < 30: sc += 12
    # ④波动率分层(0-15)
    amp = (k["high"]-k["low"])/k["close"]*100
    if 4 <= amp <= 8: sc += 15
    elif 3 <= amp < 4 or 8 < amp <= 11: sc += 10
    elif amp > 15: sc -= 5
    # ⑤资金流代理(0-15)
    if chg > 0:
        intensity = abs(chg)/max(amp, 0.1)
        sc += 15 if intensity > 0.5 else (10 if intensity > 0.3 else 5)
    elif chg < -2: sc -= 5
    # 扣分
    if has_shadow(kl, i): sc -= 10
    if rs > 68: sc -= 8
    if v > 3.5: sc -= 10
    if regime == "oscillating" and 1.5 <= v <= 2.0 and chg > 0.5: sc += 5
    return max(0, min(100, sc))

# ========= 主回测 =========
# [实际的回测循环逻辑参考 hf_q2_backtest.py 或自行实现]
# 核心结构：
#   for date in all_dates:
#     regime, ok = detect_regime(sh_kl, sh_idx[date])
#     if not ok and no holdings: continue  # 熊市空仓
#     process_stop_loss_profit(holdings, date)
#     if holdings: continue
#     scan_stocks() -> score -> sort -> pick best
#     buy next day open (T+1)

print("复制 hf_q2_backtest.py 的回测逻辑到此模板后运行")
print("参见: ~/oddindicators/scripts/hf_q2_backtest.py")
