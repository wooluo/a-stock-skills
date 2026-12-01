---
name: cb-screening
display_name_en: CB Screening (Underlying-First)
display_name: 可转债正股先行筛选
description: |
  核心哲学：正股先行，转债跟随。先筛正股趋势好的，再挑转债价格低的。
  数据流(v4)：腾讯批量扫描转债价格 → smartbox搜正股 → mootdx判正股趋势 → 排序。
  触发词：「可转债」「转债」「双低」「债」「转债筛选」
description_zh: 可转债筛选：正股先行，转债跟随。先筛正股趋势好的，再挑转债价格低的。数据流(v4) - 腾讯批量扫描转债价格 → 搜索正股 → 判正股趋势 → 排序输出。
description_en: Convertible-bond screening, underlying-first - filter for strong underlying trends first, then pick cheaply priced bonds. Pipeline - batch quote scan, underlying lookup, trend filter, ranked output.
triggers:
  - 可转债
  - 转债扫描
  - 双低策略
  - 转债盘感
  - 转债筛选
  - cb-screening
---

# 可转债正股先行筛选

## 核心哲学

**正股先行，转债跟随** — 先看正股走得好不好，走势不错的话转债也跟着不错。

```
1. 正股趋势（最关键）：完美多头/多头 优先
2. 转债价格（防守）：100-130区间，越低越安全
3. 量价配合：正股放量突破 > 缩量整理
```

---

## 数据流架构（v4 — 实战验证可用）

### ⚠️ 哪些API不可用（别再试了）
- ❌ 东财 `datacenter-web.eastmoney.com` → 所有report名都返回"报表配置不存在"
- ❌ 东财 `push2.eastmoney.com` → 返回rc=102（服务端限制）
- ❌ 问财 `iwencai.com` → 返回-8302"组件不存在"（需要特定cookie/query_id）
- ❌ 新浪 `finance.sina.com.cn` → 404
- ❌ 集思录 `jisilu.cn` → 404
- ❌ mootdx → 不能查债券（把转债代码当股票代码处理）
- ❌ 问财的"收盘价:不复权" → 返回**正股价不是转债价**

### Step 1: 腾讯API暴力扫描全量转债价格

```python
import urllib.request, re, json

# 转债代码范围：深市127xxx/128xxx，沪市110xxx/111xxx/113xxx
all_codes = []
for p in ['127','128']:
    for i in range(1,500):
        all_codes.append(f'sz{p}{i:03d}')
for p in ['110','111','113']:
    for i in range(1,500):
        all_codes.append(f'sh{p}{i:03d}')

# 腾讯批量查询，每批200个
found = []
for start in range(0, len(all_codes), 200):
    batch = all_codes[start:start+200]
    url = f'https://qt.gtimg.cn/q={",".join(batch)}'
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    raw = resp.read().decode('gbk','ignore')
    for line in raw.strip().split(';'):
        line = line.strip()
        if not line or '=' not in line: continue
        m = re.search(r'"(.+)"', line)
        if not m: continue
        parts = m.group(1).split('~')
        if len(parts) < 4: continue
        name, code, price_str = parts[1], parts[2], parts[3]
        if '转债' in name or '转2' in name or '转03' in name:
            try:
                price = float(price_str)
                if price > 50:
                    found.append({'code':code,'name':name,'price':price})
            except: pass
```

**关键点**：
- 腾讯返回格式：`v_sz128018="51~时达转债~128018~101.155~..."`，价格在 `parts[3]`
- 代码范围扫127/128(深市) + 110/111/113(沪市)，1-499即可覆盖
- 每批200个约3秒，全部跑完约30秒
- 价格<100的转债多数有信用风险（三房转债62元、岭南转债71元等），排除或单独标注

### Step 2: 腾讯smartbox搜正股代码

```python
import urllib.parse

def search_stock(keyword):
    """用smartbox搜正股：关键词 → 股票代码+名称"""
    url = f"https://smartbox.gtimg.cn/s3/?v=2&q={urllib.parse.quote(keyword)}&t=all"
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=5)
    raw = resp.read().decode('gbk','ignore')
    for part in raw.split('^'):
        m = re.search(r'(sz|sh)~(\d{6})~(.+?)~.*?GP-A', part)
        if m:
            return m.group(2), m.group(3)
    return None, None

# 使用：从转债名称提取关键词
kw = name.replace('转债','').replace('转2','').replace('转02','').replace('转03','')
stock_code, stock_name = search_stock(kw)
```

**注意**：
- 关键词用转债名去掉"转债/转2/转02/转03"即可
- 部分转债搜不到正股（国君→搜到"国君"无结果，需手动处理）
- 每只约0.5秒，100只约50秒

### Step 3: mootdx判断正股趋势

```python
from mootdx.quotes import Quotes
client = Quotes.factory(market='std')

def get_trend(stock_code):
    df = client.bars(symbol=stock_code, frequency=9, offset=30)
    if df is None or len(df) < 5: return None
    closes = df['close'].values
    vols = df['vol'].values
    last = closes[-1]
    ma5 = sum(closes[-5:]) / 5
    ma10 = sum(closes[-10:]) / 10 if len(closes) >= 10 else 0
    ma20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else 0

    if ma20 > 0 and last > ma5 > ma10 > ma20: return '完美多头', 100
    elif ma10 > 0 and last > ma5 > ma10: return '多头', 80
    elif last > ma5: return '短多', 60
    elif ma5 > ma10: return '震荡偏多', 50
    else: return '空头', 20
```

---

## 输出格式（正股趋势优先排序）

按正股趋势评分降序排列，同分按转债价格升序：

```
⭐⭐⭐ 完美多头（正股MA5>MA10>MA20，收盘>MA5）
转债        价格    正股        现价    涨跌
────────────────────────────────────────────────
时达转债    101元   新时达      14.91   +1.7%
亨通转债    109元   亨通光电    97.09   +6.2%
模塑转债    110元   模塑科技    18.01   +8.6%
兴森转债    110元   兴森科技    40.86   +2.6%

⭐⭐ 多头（收盘>MA5>MA10）
格力转债    106元   格力电器    39.45   -0.1%
特发转2     106元   特发信息    18.41   +1.9%
...
```

---

## ⚠️ 关键陷阱

### 问财查不到转债真实价格
- **问财的`收盘价:不复权`返回的是正股价不是转债价！**
- 问财的`最新价`也是正股价
- 绝对不要用问财获取转债价格

### 东财datacenter接口不可用
- 所有RPT_*报表名都返回"报表配置不存在"
- push2接口返回rc=102
- 不要浪费时间尝试东财API

### 转债代码→正股代码映射
- 没有直接API能查映射关系
- 必须用腾讯smartbox通过转债名称关键词反查正股
- 部分转债名无法精确匹配正股（如"国君转债"搜不到"国泰君安"）

### mootdx不能查债券
- `client.bars(symbol='128018')` 会把128018当成600839
- mootdx只适合查正股K线，不查转债

### 数据源分工（已验证可用）
| 数据需求 | 数据源 | 状态 |
|---------|--------|------|
| 转债价格 | 腾讯 `qt.gtimg.cn` 批量扫描 | ✅ 可用 |
| 正股代码 | 腾讯 `smartbox.gtimg.cn/s3/` | ✅ 可用 |
| 正股K线/趋势 | mootdx `client.bars()` | ✅ 可用 |
| 全量转债列表 | 腾讯暴力扫描（扫代码范围） | ✅ 可用 |
| 转股溢价率 | 暂缺 | ❌ |

### 限流与性能
- 腾讯API：每批200个，无限流，约3秒/批
- smartbox：每只0.5秒，100只约50秒
- mootdx：每只0.1秒
- 全流程（扫描+搜正股+趋势）：约2-3分钟

---

## 完整脚本

见 `scripts/cb_scan_prices.py`（Step 1: 扫描转债价格）
见 `scripts/cb_scan_trend.py`（Step 2+3: 搜正股+判趋势）

```bash
# 分步执行
python3 scripts/cb_scan_prices.py > /tmp/cb_prices.json
python3 scripts/cb_scan_trend.py > /tmp/cb_results.json
```

---

## ⚠️ 只做沪市可转债（用户佣金约束，2026-06-04确认）

首创证券可转债佣金：**沪市万2，深市万10**（深市是沪市5倍！）。
小资金T+0交易中，深市万10的佣金会严重侵蚀利润。

**筛选规则**：只保留110/111/113开头的沪市转债，排除127/128开头的深市转债。

```python
# 过滤深市转债
cb_results = [cb for cb in cb_results if cb['code'].startswith(('110', '111', '113'))]
```

**例外**：如果深市转债有极好的正股趋势+极低价格（如<105元），可少量参与，但需注意佣金成本。

### 已验证的纯沪市转债Top5（2026-06-04）

| 转债 | 价格 | 正股 | 正股趋势 |
|------|------|------|---------|
| 亨通转债(110056) | 109元 | 亨通光电 | 完美多头 |
| 格力转债(110030) | 106元 | 格力电器 | 多头 |
| 华安转债(110067) | ~110元 | 华安证券 | 多头 |
| 烽火转债(110062) | ~110元 | 烽火通信 | 多头 |
| 光大转债(113011) | ~110元 | 光大银行 | 多头 |

---

## 关联技能

- **`stock-screening`** — 正股选股方法论
- **`main-force-against-retail`** — 正股资金流向
