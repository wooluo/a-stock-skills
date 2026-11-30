# 本地K线缓存深度分析

> 用户偏好：本地缓存（`~/oddindicators/data/klines_cache/`）有全量历史K线（1990s至今），
> 比API（限120根）更强大。**盘前/盘后分析优先用本地缓存，不用去拉API。**

## 缓存位置与结构

```
~/oddindicators/data/klines_cache/{6位代码}.json
```

格式：
```json
{
  "code": "000829",
  "name": "天音控股",
  "fetched_at": "2026-06-03 19:35",
  "count": 6454,
  "klines": [
    {"date": "1997-12-02", "open": ..., "high": ..., "low": ..., "close": ..., "volume": ...},
    ...
    {"date": "2026-06-03", "open": 8.60, "high": 9.38, "low": 8.50, "close": 9.01, "volume": 52309041}
  ]
}
```

⚠️ `klines` 中的金额字段是 `volume`（成交量=股数），不是成交额。成交额需从腾讯/新浪API获取。

## 可做的深度分析

### 1. 历史百分位

当前价格在全部历史K线中的位置——直观判断估值高低。

```python
with open(f'~/oddindicators/data/klines_cache/{code}.json') as f:
    d = json.load(f)
closes = [k['close'] for k in d['klines']]
sorted_closes = sorted(closes)
rank = sum(1 for x in sorted_closes if x <= current_price)
pct = rank / len(closes) * 100
# pct < 30% = 历史低位, > 70% = 历史高位
```

### 2. 多周期均线矩阵（MA5 ~ MA250）

利用全量历史计算7个周期的均线，判断中长期趋势结构。

```python
mas = {}
for period in [5, 10, 20, 30, 60, 120, 250]:
    mas[period] = sum(closes[-period:]) / period
    tag = "🟢" if current_price >= mas[period] else "🔴"
    print(f"MA{period:<4} = {mas[period]:.3f}  {tag}")
```

均线排列评分（10分制）：
- 完美多头(MA5>MA10>MA20>MA60>MA120) → 10分
- 多头(MA5>MA20>MA60) → 8分
- 短多长空(MA5>MA20但MA20<MA60) → 4分
- 空头(MA5<MA20<MA60) → 2分
- 震荡 → 5分

### 3. 历史模式回测（🎯 本机缓存的核心价值）

利用数万根K线做**条件模式识别回测**，比任何技术指标都有说服力。

#### 模板：超卖反弹回测

```python
# 条件：价格跌穿MA60下方X% + 单日涨幅>Y%
n = len(closes)
similar = []
for i in range(60, n):
    ma60 = sum(closes[i-60:i]) / 60
    if closes[i] < ma60 * 0.9 and (closes[i]/closes[i-1]-1)*100 > 4:
        fwd_5 = (closes[min(i+5, n-1)] / closes[i] - 1) * 100 if i+5 < n else 0
        fwd_20 = (closes[min(i+20, n-1)] / closes[i] - 1) * 100 if i+20 < n else 0
        similar.append({"date": dates[i], "close": closes[i], "fwd_5": fwd_5, "fwd_20": fwd_20})

print(f"命中{len(similar)}次, 后5日均值{sum(s)/len(s):+.1f}% (胜率{win_rate:.0f}%)")
```

#### 模板：MA20突破回测

```python
breakouts = []
for i in range(60, n):
    ma20_now = sum(closes[i-20:i]) / 20
    ma20_prev = sum(closes[i-21:i-1]) / 20
    if closes[i-1] < ma20_prev and closes[i] > ma20_now:
        fwd_10 = (closes[min(i+10, n-1)] / closes[i] - 1) * 100 if i+10 < n else 0
        fwd_20 = (closes[min(i+20, n-1)] / closes[i] - 1) * 100 if i+20 < n else 0
        fwd_60 = (closes[min(i+60, n-1)] / closes[i] - 1) * 100 if i+60 < n else 0
        breakouts.append({"date": dates[i], "close": closes[i], "fwd_10": fwd_10, "fwd_20": fwd_20, "fwd_60": fwd_60})
```

#### 其他实用回测模式

| 模式 | 条件 | 用途 |
|------|------|------|
| 金叉 | MA5上穿MA20 | 判断金叉后的胜率/幅度 |
| 死叉 | MA5下穿MA20 | 判断死叉后的平均跌幅 |
| 放量突破 | 量>5日均量×2 + 涨幅>3% | 突破有效性验证 |
| 底部放量 | 价格在MA60下方 + 量>5日均量×3 | 底部吸筹判断 |
| 连续下跌反弹 | 连跌N天后首次收阳 | 反弹力度判断 |

### 4. 持仓相关性分析

```python
# 计算两只股票历史价格的相关性
min_len = min(len(closes_A), len(closes_B))
pairs = [(closes_A[-i], closes_B[-i]) for i in range(1, min_len+1)]
avg_a = sum(a for a,_ in pairs) / len(pairs)
avg_b = sum(b for _,b in pairs) / len(pairs)
num = sum((a-avg_a)*(b-avg_b) for a,b in pairs)
den = (sum((a-avg_a)**2 for a,_ in pairs) * sum((b-avg_b)**2 for _,b in pairs))**0.5
corr = num/den if den>0 else 0
# corr > 0.7 = 高度相关（组合需防同跌）
# corr < 0.3 = 分散配置有效
```

### 5. ATR计算（全量VS仅120根）

```python
# 用250根算比仅20根更稳定
trs = []
for i in range(1, min(n, 250)):
    tr = max(highs[-i] - lows[-i],
             abs(highs[-i] - closes[-i-1]),
             abs(lows[-i] - closes[-i-1]))
    trs.append(tr)
atr_250 = sum(trs) / len(trs)
```

## 数据流优先级

```
盘前/盘后分析:
  1️⃣ 本地K线缓存（主数据源）— 全量历史，无需网络
  2️⃣ 腾讯/新浪实时行情 — 补最新日期的收盘价
  3️⃣ thsdk wencai_nlp — 补资金流向/散户变化/券商目标价
  4️⃣ 树莓派数据库 — SSH user@<PI-IP>(免密) 或 MariaDB直连 stock@<PI-IP>:3306/astock

盘中实时分析:
  1️⃣ 新浪/腾讯实时行情API（最新价/成交额）
  2️⃣ thsdk wencai_nlp（资金流向）
  3️⃣ 本地缓存（均线参考）
```

## 合并 mootdx 当日数据与本地缓存

缓存数据截止前一个交易日。分析当日行情时需用 mootdx 补充当日K线。

### ⚠️ mootdx 陷阱

1. **指数代码崩溃**: `client.bars(symbol='999999')` 对上证综指等指数会抛
   `ValueError: time data "10177-81-66 15:00"`，因为 mootdx 解析指数datetime格式有bug。
   **解决方案**: 指数数据直接从本地缓存读（`000001.json`=上证, `399001.json`=深成指, `399006.json`=创业板），
   或用腾讯API `qt.gtimg.cn/q=sh000001` 拿最新收盘价。

2. **成交量单位不匹配**: mootdx `bars()` 返回的 `vol` 字段单位与缓存中的 `volume` 不同。
   - 缓存 volume ≈ 股数（如天音 52309041）
   - mootdx vol ≈ 手数（如天音 455148）
   - 比例约 100:1，但不完全固定。**合并时不要混用成交量字段做计算**，统一用缓存的volume序列。
   mootdx 的 vol 仅用于算"今日量比"（今日vol / 昨5日缓存vol × 均值），不做绝对值比较。

3. **frequency 参数**: 日线用 `frequency=9`（不是默认），周线 `frequency=8` 盘中返回异常（全是分时数据），
   月线 `frequency=6` 正常。

### 正确的合并模式

```python
import json, numpy as np
from mootdx.quotes import Quotes

client = Quotes.factory(market='std')

# 1. 读缓存
with open(f'~/oddindicators/data/klines_cache/{code}.json') as f:
    data = json.load(f)
bars = data['klines']  # ⚠️ 不是 data['data']，是 data['klines']

closes = np.array([b['close'] for b in bars])
highs = np.array([b['high'] for b in bars])
lows = np.array([b['low'] for b in bars])
vols = np.array([b['volume'] for b in bars])

# 2. 用 mootdx 补今日数据
df = client.bars(symbol=code, frequency=9, offset=1)
if df is not None and len(df) > 0:
    today = df.iloc[-1]
    closes = np.append(closes, today['close'])
    highs = np.append(highs, today['high'])
    lows = np.append(lows, today['low'])
    vols = np.append(vols, today['vol'] * 100)  # ⚠️ mootdx vol×100 ≈ 缓存 volume

# 3. 后续计算全部基于合并后的 numpy 数组
```

## 缓存更新

缓存由 `oddindicators` 的cron每日收盘后更新（17:00+），数据截止前一个交易日。
如果要查当日的盘中K线，需用API补充。
