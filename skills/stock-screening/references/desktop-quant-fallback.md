# 台式机量化降级方案（本地K线缓存）

## 背景

台式机 `~/oddindicators/.venv/` 为空（无pandas/numpy/arch/hmmlearn/sklearn），`quant_models.py` 和 `quant_enhance.py` 均无法运行（需要 mootdx/akshare 拉数据）。但台式机有完整的K线缓存（`data/klines_cache/`，5301只）。

## 替代方案

用纯stdlib（json, os, math）从本地K线缓存手动计算五项量化指标：

```python
import json, os, math

cache_dir = 'data/klines_cache'

def analyze_stock(code, name):
    fp = os.path.join(cache_dir, f'{code}.json')
    with open(fp) as f:
        d = json.load(f)
    klines = d['klines']
    closes = [float(k['close']) for k in klines]
    vols = [get_vol(k) for k in klines]
    n = len(closes)
    curr = closes[-1]
    
    # MA计算
    ma5 = sum(closes[-5:])/5 if n>=5 else None
    ma10 = sum(closes[-10:])/10 if n>=10 else None
    ma20 = sum(closes[-20:])/20 if n>=20 else None
    ma60 = sum(closes[-60:])/60 if n>=60 else None
    
    # 波动率(20日)
    log_rets = [math.log(closes[i]/closes[i-1]) for i in range(-20, 0)]
    vol20 = math.sqrt(sum((r-sum(log_rets)/len(log_rets))**2 for r in log_rets)/len(log_rets)) * math.sqrt(252)
    
    # RSI(14)
    gains = losses = 0
    for i in range(-14, 0):
        d = closes[i] - closes[i-1]
        if d > 0: gains += d
        else: losses += abs(d)
    rsi14 = 100 - 100/(1+(gains/14)/(losses/14)) if losses > 0 else 100
    
    # 量比
    avg_vol5 = sum(vols[-6:-1])/5
    vol_ratio = vols[-1]/avg_vol5 if avg_vol5 > 0 else 1
    
    # 涨跌幅
    chg5d = (curr-closes[-6])/closes[-6]*100 if n>=6 else None
    chg20d = (curr-closes[-21])/closes[-21]*100 if n>=21 else None
    
    # ── HMM替代：简单趋势判断 ──
    ma30 = sum(closes[-30:])/30 if n>=30 else curr
    hmm_state = '强势' if curr > ma30 * 1.05 else '弱势' if curr < ma30 * 0.95 else '震荡'
    
    # ── Kelly替代：60日收益率均值/方差 ──
    if n >= 60:
        daily_rets = [closes[i]/closes[i-1]-1 for i in range(-60, 0)]
        avg_ret = sum(daily_rets)/len(daily_rets)
        var_ret = sum((r-avg_ret)**2 for r in daily_rets)/len(daily_rets)
        kelly = avg_ret/var_ret if var_ret > 0 else 0
        kelly_quarter = kelly/4
    else:
        kelly_quarter = 0
    
    # ── PCA替代：均线排列评分 ──
    pca_score = 0
    if ma5 and curr > ma5: pca_score += 15
    if ma10 and curr > ma10: pca_score += 15
    if ma20 and curr > ma20: pca_score += 15
    if ma60 and curr > ma60: pca_score += 15
    pca_dir = '偏多' if pca_score >= 45 else '偏空' if pca_score <= 15 else '中性'
    
    # ── 量价背离：威科夫5状态 ──
    vr = vol_ratio
    vp_state = '正常'
    if vr > 1.5 and chg5d and chg5d > 3: vp_state = '放量突破'
    elif vr > 1.1 and chg5d and chg5d > 1: vp_state = '量价齐升'
    elif vr < 0.8 and chg5d and abs(chg5d) < 3: vp_state = '缩量蓄势'
    elif vr < 0.7 and chg5d and chg5d < -1 and chg5d > -5: vp_state = '缩量洗盘'
    elif vr > 1.3 and chg5d and chg5d < 1: vp_state = '放量滞涨'
    elif vr < 0.8 and chg5d and chg5d < -1: vp_state = '缩量下跌'
    elif vr > 1.5 and chg5d and chg5d < -3: vp_state = '放量暴跌'
    
    # ── 综合评分（五维各20分） ──
    hmm_score = 20 if hmm_state == '强势' else 10 if hmm_state == '震荡' else 3
    kelly_score = 20 if kelly_quarter >= 0.12 else 12 if kelly_quarter >= 0.05 else 6 if kelly_quarter > 0 else 0
    pca_s = 20 if pca_dir == '偏多' and pca_score >= 50 else 15 if pca_dir == '偏多' else 10 if pca_dir == '中性' else 3
    garch_score = 20 if 0.20 <= vol20 <= 0.45 else 12 if vol20 < 0.45 else 5
    vp_scores = {'放量突破': 18, '量价齐升': 15, '缩量蓄势': 14, '缩量洗盘': 12,
                 '正常': 10, '放量滞涨': 4, '缩量下跌': 3, '放量暴跌': 2}
    vp_score = vp_scores.get(vp_state, 10)
    
    total = hmm_score + kelly_score + pca_s + garch_score + vp_score
    
    # 矛盾惩罚
    if (hmm_state == '强势' and pca_dir == '偏空') or (hmm_state == '弱势' and pca_dir == '偏多'):
        total -= 15
```

## 评分等级

| 总分 | 评级 | 标签 |
|------|------|------|
| ≥75  | 🔥 强烈 | 多重信号共振 |
| ≥60  | ✅ 持有 | 多数指标看多 |
| ≥45  | ⚠️ 观望 | 中性偏多 |
| ≥30  | 🔶 弱势 | 风险信号 |
| <30  | 🔴 危险 | 全线弱势 |

## 与标准版差异

| 指标 | 标准版(quant_models.py) | 降级版(本地缓存) |
|------|------------------------|------------------|
| HMM | GaussianHMM 3状态 | MA30偏离度判断 |
| Kelly | 累积收益法+回撤罚金 | 60日均值/方差 |
| PCA | 11维技术指标PC1 | 4条均线排列打分 |
| GARCH | arch_model(1,1) | 20日年化波动率分层 |
| 量价 | GARCH残差背离 | 威科夫5状态 |
| 数据源 | mootdx/akshare实时 | 本地JSON缓存 |

## 已知偏差

- Kelly值系统性偏高（因60日窗口短，均值/方差不稳定），遇极端值（>100%）需人工审查
- HMM替代方案无法捕捉HMM的隐状态转移，仅反映当前偏离度
- PCA替代只用了4条均线，丢失了KDJ/MACD/布林等维度信息
