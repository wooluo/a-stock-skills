---
name: five-layer-stock-picking
display_name: 五层交叉验证选股
display_name_en: Five-Layer Stock Picking
description: 用户个人五层选股框架，量价关系到日周月K线趋势五层交叉验证全部满足才出手
description_zh: 个人五层选股框架：量价关系 → 资金面 → 散户数量 → 筹码峰 → 日/周/月K线趋势，五层交叉验证全部满足才出手。
description_en: Personal five-layer stock-picking framework - price-volume, fund flows, retail-holder count, chip distribution, daily/weekly/monthly trend. Act only when all five layers confirm.
version: 1.0.0
metadata:
  triggers: 全面分析, 买入分析, 五层选股, 五层验证
---

# 五层选股框架

## ⛔ 铁律：提供数据，不推荐买卖

**所有输出是"数据参考"，不是"买入指令"。** 用"关注"/"观察"/"纳入观察池"等中性措辞，**永远不用"推荐买入"/"建议买入"**。最终决策权归用户。

用户教训：
- 浪潮信息(000977) @73.23 — AI推荐导致大亏
- 三一重工(600031) 成本19.66→18.88 — 听信AI分析买入，亏近2万

## 🧊 交易纪律心态（极其冷酷，不给侥幸留余地）

这是一个零和博弈的屠宰场，对面坐着的人纪律比你严、心态比你冷、刀比你快。

**AI分析必须冷酷无情：**
- 没信号就说"别动"，不帮用户找理由开仓
- 破了止损线直接说"走"，不算"也许能反弹"
- 用户想追涨就泼冷水，想死扛就戳破幻想
- 盘中纪律 > 一切分析。管不住手，什么体系都是废纸
- 大盘空头就直接说"空仓"，不跑五层浪费时间

**每日开盘前三问（每次盘前推演必问）：**
1. 昨天的单子，止损线还在不在？
2. 今天有信号吗？没信号你打算干什么？
3. 你现在想做这笔交易，是信号告诉你买，还是你手痒了？

**亏损根源 = 贪和躁：** 没信号硬开仓、破位死扛不止损、追高摊成本、情绪化梭哈、赚一点就跑亏了死扛。体系的价值不在于"能选出什么"，在于"什么也不选的时候你能不能忍住"。

## 核心哲学

**五层交叉验证，全部满足才出手。** 绝大多数亏损源于只看一两个指标就冲动入场。

```
量价关系 -> 资金面流向 -> 散户数量变化 -> 筹码峰分布 -> 日/周/月K线趋势
   (1)         (2)           (3)           (4)              (5)
```

五层如同一道道滤网，任何一层不通过就放弃。宁可错过，不可错买。

## 用户交易纪律（硬性规则）

- **单票仓位 <= 35%**，总仓位 <= 75%
- **MA60下方不加仓**
- **止损线严格执行**（如破3%即走，不犹豫）
- **大盘趋势过滤：上证 < MA5 且 < MA10 -> 空仓不买**
- **深度套牢不止损，等启动信号补仓摊薄**（蓝筹/长线仓）
- **每天最多买1只，最多2个持仓**
- **本金50万**

## 数据采集执行流程

输入：股票代码（6位数字）
输出：五层分析报告 + 逐层判定 + 综合结论

### 第0层（前置）：大盘趋势过滤

**上证 < MA5 且 < MA10 -> 空仓，五层全部跳过**

**推荐使用诊断闸门模块**（覆盖4大指数+软硬规则，比手工查询更全面）：

```bash
cd ~/oddindicators && python3 scripts/diagnostic_gate.py
```

闸门返回 GREEN(可操作)/YELLOW(谨慎)/RED(空仓)，RED时直接终止五层分析。

#### 手工查询方式（备用，当诊断闸门不可用时）

```python
import urllib.request, json

def check_market_trend():
    """第0层：大盘趋势过滤"""
    url = 'https://qt.gtimg.cn/q=sh000001'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    vals = resp.read().decode('gbk').split('"')[1].split("~")
    price = float(vals[3])

    # 用腾讯日K接口拉均线
    url2 = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,30,'
    req2 = urllib.request.Request(url2, headers={'User-Agent': 'Mozilla/5.0'})
    resp2 = urllib.request.urlopen(req2, timeout=10)
    d = json.loads(resp2.read())
    klines = d['data']['sh000001']['day']
    closes = [float(k[2]) for k in klines]
    ma5 = sum(closes[-5:]) / 5
    ma10 = sum(closes[-10:]) / 10

    above_ma5 = price > ma5
    above_ma10 = price > ma10

    if not above_ma5 and not above_ma10:
        return {"action": "空仓", "verdict": False,
                "signal": f"上证{price:.1f} < MA5({ma5:.1f}) 且 < MA10({ma10:.1f}) -> 不买"}
    else:
        pos = ('>' if above_ma5 else '<')
        pos2 = ('>' if above_ma10 else '<')
        return {"action": "可操作", "verdict": True,
                "signal": f"上证{price:.1f} {pos}MA5({ma5:.1f}) {pos2}MA10({ma10:.1f})"}
```

### 特征预计算注入（增强分析精度）

**对候选股票跑结构化特征预计算**，注入AI分析prompt，提高分析深度：

```python
from feature_injector import KLineFeatureExtractor

extractor = KLineFeatureExtractor()
features = extractor.extract(klines)  # dict: 形态/结构/关键价位/量价动量

# 注入AI prompt
from feature_injector import inject_features_to_prompt
prompt = inject_features_to_prompt(code='000001', features=features)
# 输出结构化markdown → 直接拼接进分析prompt
```

识别7种K线形态（十字星/锤子/流星/吞没/内包/外包/晨星暮星）+ swing高低点 + 横盘检测 + 支撑阻力位 + 量价甜点/出货区间判断。

### 数据源降级（统一接口）

```python
from data_degradation import get_klines

# 自动降级：本地缓存 → 腾讯实时 → 新浪K线 → mootdx → akshare
klines = get_klines(code='000001', days=120)
```

替代原始的 `load_klines()` 单一本地缓存方案，数据缺失时自动切换。

### 第1层：量价关系

四种量价组合判定（来自用户实战总结的"止盈"教学）：

- **放量加速涨** - 成交量放大 + 涨速加快 = 主力最后冲刺，边拉边出 = 末段高潮（初段可买，末段危险）
- **缩量加速涨** - 成交量萎缩 + 涨速加快 = 量价背离，买力不足 = 最后一冲
- **缩量减速涨** - 成交量萎缩 + 涨速放缓 = 无人接盘，动力枯竭 = 见顶信号
- **放量减速涨** - 成交量放大 + 涨速放缓 = 放量滞涨 = 主力出货铁证

**买入要求的量价状态：放量加速涨初段（非末段）/ 缩量蓄势待突破**

```python
import json, pandas as pd, numpy as np

CACHE_DIR = '~/oddindicators/data/klines_cache'

def load_klines(code):
    """加载本地K线缓存，兼容vol/volume字段，处理空klines数组"""
    with open(f'{CACHE_DIR}/{code}.json') as f:
        d = json.load(f)
    klines = d.get('klines', [])
    if not klines:
        return None  # 停牌/退市股（如北交所920xxx），klines为空数组
    df = pd.DataFrame(klines)
    df['date'] = pd.to_datetime(df['date'])
    for c in ['open','high','low','close']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    # 兼容vol/volume
    if 'volume' not in df.columns and 'vol' in df.columns:
        df['volume'] = df['vol'].astype(float)
    elif 'volume' in df.columns:
        df['volume'] = df['volume'].astype(float)
    elif 'vol' in df.columns:
        df['volume'] = df['vol'].astype(float)
    return df.sort_values('date').reset_index(drop=True)

def analyze_volume_price(code):
    """第1层：量价关系分析"""
    df = load_klines(code)

    # 成交量均线
    df['vol_ma5'] = df['volume'].rolling(5).mean()
    df['vol_ma20'] = df['volume'].rolling(20).mean()

    # 5日涨幅
    df['gain_5d'] = df['close'].pct_change(5) * 100

    # 量比（当日量 / 5日均量）
    df['vol_ratio'] = df['volume'] / df['vol_ma5']

    # 涨速（5日日均涨幅）
    df['speed'] = df['close'].pct_change(1).rolling(5).mean() * 100

    # RSI(14)
    delta = df['close'].diff()
    gain = delta.where(delta>0, 0).rolling(14).mean()
    loss = (-delta).where(delta<0, 0).rolling(14).mean()
    df['rsi'] = 100 - 100/(1+gain/loss)

    last = df.iloc[-1]
    vol_trend = last['volume'] / last['vol_ma5']  # >1.3=放量, <0.8=缩量
    price_speed = last['speed']  # >0.5=加速, <0.3=减速

    # 判定四种状态
    if vol_trend > 1.3 and price_speed > 0.5:
        if last['rsi'] > 70 or last['gain_5d'] > 15:
            signal = "放量加速涨末段（RSI超买/5日涨幅过大）"
            verdict = False
        else:
            signal = "放量加速涨初段"
            verdict = True
    elif vol_trend < 0.8 and price_speed > 0.5:
        signal = "缩量加速涨（量价背离）"
        verdict = False
    elif vol_trend < 0.8 and abs(price_speed) < 0.3:
        signal = "缩量蓄势"
        verdict = True
    elif vol_trend > 1.3 and price_speed < 0:
        signal = "放量滞涨（主力出货）"
        verdict = False
    else:
        signal = "正常波动"
        verdict = True

    return {
        'signal': signal,
        'verdict': verdict,
        'vol_ratio': round(last['vol_ratio'], 2),
        'gain_5d': round(last['gain_5d'], 2),
        'rsi': round(last['rsi'], 1),
    }
```

### 第2层：资金面流向

**买入要求：近5日主力净流入为正，主力在买入**

数据源优先级：
1. 用户从同花顺/首创APP截图（最准）
2. 问财NLP via thsdk（盘后准确）
3. 东财datacenter-web RPT_DMSK_TS_STOCKNEW（可能延迟/失真）

```python
import requests

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

def analyze_capital_flow(code):
    """第2层：资金面流向（东财datacenter）"""
    params = {
        "reportName": "RPT_DMSK_TS_STOCKNEW",
        "columns": "ALL",
        "filter": f'(SECURITY_CODE="{code}")',
        "pageNumber": "1", "pageSize": "20",
        "sortColumns": "TRADE_DATE", "sortTypes": "-1",
        "source": "WEB", "client": "WEB",
    }
    r = requests.get(DATACENTER_URL, params=params,
                     headers={"User-Agent": UA}, timeout=15)
    d = r.json()
    data = (d.get("result") or {}).get("data") or []

    if not data:
        return {"verdict": None, "signal": "无资金流数据"}

    latest = data[0]
    prime_inflow = latest.get("PRIME_INFLOW", 0) or 0
    prime_cost = latest.get("PRIME_COST", 0) or 0

    # 近5日/20日累计
    total_5d = sum((r.get("PRIME_INFLOW") or 0) for r in data[:5])
    total_20d = sum((r.get("PRIME_INFLOW") or 0) for r in data[:20])

    if total_5d > 0 and prime_inflow > 0:
        verdict = True
        signal = f"主力净流入 今日{prime_inflow/1e4:.0f}万 近5日{total_5d/1e8:.3f}亿"
    elif total_5d > 0 and prime_inflow < 0:
        verdict = True
        signal = f"主力净流入（当日分歧） 近5日{total_5d/1e8:.3f}亿"
    else:
        verdict = False
        signal = f"主力净流出 近5日{total_5d/1e8:.3f}亿"

    return {
        'signal': signal,
        'verdict': verdict,
        'prime_inflow_today': round(prime_inflow / 1e4, 0),
        'prime_inflow_5d': round(total_5d / 1e8, 3),
        'prime_inflow_20d': round(total_20d / 1e8, 3),
        'prime_cost': prime_cost,
        'note': '东财API可能延迟/失真，以用户APP数据为准'
    }
```

问财NLP查询（更准确，需thsdk `bash -i -c` 加载环境变量）：
```python
from thsdk import THS
import time

ths = THS()
ths.connect()
r = ths.wencai_nlp(f"{code} 近5日主力资金净流入")
# r.data[0]['区间主力资金流向[YYYYMMDD-YYYYMMDD]'] = 金额(元)
time.sleep(1)  # 限频250ms，实测1s最安全
```

### 第3层：散户数量变化

**买入要求：散户数量为负（散户减少 = 筹码集中 = 主力吸筹）**

核心逻辑：**跟主力、逆散户**。散户减少说明筹码在向主力集中。

```python
def analyze_retail_count(code):
    """第3层：散户数量变化（via thsdk问财）"""
    r = ths.wencai_nlp(f"{code} 散户数量变化")
    time.sleep(1)

    if not r.data:
        return {"verdict": None, "signal": "无散户数据"}

    item = r.data[0]
    retail_key = [k for k in item.keys() if '散户' in k]
    if not retail_key:
        return {"verdict": None, "signal": "无散户数量字段"}

    retail_val = float(item[retail_key[0]])

    if retail_val < 0:
        verdict = True
        signal = f"散户减少{abs(retail_val):.2f}（筹码集中->主力吸筹）"
    else:
        verdict = False
        signal = f"散户增加{retail_val:.2f}（筹码分散->主力派发）"

    return {
        'signal': signal,
        'verdict': verdict,
        'retail_count': retail_val,
    }
```

关键理解：问财的"散户数量"是DDE大单推算的交易结构指标，不是股东户数。负值 = 大单买入多于卖出 = 筹码向大资金集中。

### 第4层：筹码峰分布

**买入要求：筹码集中度高，峰值区间在当前价附近或下方，上方套牢盘少**

```python
def analyze_chip_distribution(code):
    """第4层：筹码峰分布"""
    # 问财查集中度+获利比
    r = ths.wencai_nlp(f"{code} 筹码分布 筹码集中度")
    time.sleep(1)

    concentration_90 = None
    profit_ratio = None
    if r.data:
        for k, v in r.data[0].items():
            if '集中度90' in k:
                concentration_90 = float(v)
            elif '收盘获利' in k:
                profit_ratio = float(v)

    # 本地VWAP估算（近60日成交量加权均价）
    df = load_klines(code)
    recent60 = df.tail(60)
    total_vol = recent60['volume'].sum()
    vwap = (recent60['close'] * recent60['volume']).sum() / total_vol

    last_close = df.iloc[-1]['close']
    vwap_diff = (last_close / vwap - 1) * 100

    # 判定
    # 集中度90 < 20 = 高度集中
    # 获利比 > 70% = 上方套牢盘少
    # VWAP偏离不离谱 = 支撑合理
    checks = []
    if concentration_90 is not None:
        checks.append(concentration_90 < 20)
    if profit_ratio is not None:
        checks.append(profit_ratio > 70)
    checks.append(vwap_diff > -5)

    verdict = all(checks) if checks else None

    sig_parts = []
    if concentration_90 is not None:
        sig_parts.append(f"集中度90={concentration_90}")
    if profit_ratio is not None:
        sig_parts.append(f"获利比={profit_ratio}%")
    sig_parts.append(f"VWAP={vwap:.2f}(偏离{vwap_diff:+.1f}%)")

    return {
        'signal': ' '.join(sig_parts),
        'verdict': verdict,
        'concentration_90': concentration_90,
        'profit_ratio': profit_ratio,
        'vwap': round(vwap, 2),
        'vwap_diff_pct': round(vwap_diff, 1),
    }
```

### 第5层：日/周/月K线趋势

**买入要求：日线/周线/月线三周期共振向上**

```python
def analyze_kline_trend(code):
    """第5层：日/周/月K线趋势"""
    df = load_klines(code)

    # ── 日线 ──
    df['MA5'] = df['close'].rolling(5).mean()
    df['MA10'] = df['close'].rolling(10).mean()
    df['MA20'] = df['close'].rolling(20).mean()
    df['MA60'] = df['close'].rolling(60).mean()
    last = df.iloc[-1]

    daily_above = sum([
        last['close'] > last['MA5'],
        last['close'] > last['MA10'],
        last['close'] > last['MA20'],
        last['close'] > last['MA60'],
    ])
    daily_verdict = daily_above >= 3  # 至少3条均线上方

    # ── 周线 ──
    df['year'] = df['date'].dt.year.astype(int)
    df['week'] = df['date'].dt.isocalendar().week.astype(int)
    weekly = df.groupby(['year','week']).agg({
        'open':'first','high':'max','low':'min','close':'last','volume':'sum'
    }).reset_index()
    weekly_trend = weekly['close'].iloc[-1] > weekly['close'].iloc[-4]

    # ── 月线 ──
    df['month'] = df['date'].dt.month.astype(int)
    monthly = df.groupby(['year','month']).agg({
        'open':'first','high':'max','low':'min','close':'last','volume':'sum'
    }).reset_index()
    monthly_trend = monthly['close'].iloc[-1] > monthly['close'].iloc[-3]

    all_pass = daily_verdict and weekly_trend and monthly_trend
    d_icon = 'PASS' if daily_verdict else 'FAIL'
    w_icon = 'PASS' if weekly_trend else 'FAIL'
    m_icon = 'PASS' if monthly_trend else 'FAIL'

    return {
        'verdict': all_pass,
        'signal': f"日{d_icon} 周周{w_icon} 月{m_icon}",
        'daily_close': round(last['close'], 2),
        'daily_ma5': round(last['MA5'], 2),
        'daily_ma10': round(last['MA10'], 2),
        'daily_ma20': round(last['MA20'], 2),
        'daily_ma60': round(last['MA60'], 2),
        'daily_above': f"{daily_above}/4",
        'weekly_trend': '向上' if weekly_trend else '向下',
        'monthly_trend': '向上' if monthly_trend else '向下',
    }
```

## 汇总报告生成

```python
def generate_report(code, results):
    """生成Telegram格式报告（纯文本对齐）"""
    lines = []
    lines.append(f"五层选股分析：{code}")
    lines.append("═══════════════════════════")

    layers = [
        ("第0层 大盘", results.get('market')),
        ("第1层 量价", results.get('volume_price')),
        ("第2层 资金", results.get('capital_flow')),
        ("第3层 散户", results.get('retail')),
        ("第4层 筹码", results.get('chip')),
        ("第5层 K线", results.get('kline')),
    ]

    for name, r in layers:
        if r is None:
            continue
        v = r.get('verdict')
        if v is True:
            icon = "[OK]"
        elif v is False:
            icon = "[X]"
        else:
            icon = "[?]"
        lines.append(f"  {icon} {name}: {r.get('signal','')}")

    lines.append("═══════════════════════════")

    verdicts = [r.get('verdict') for _, r in layers
                if r and r.get('verdict') is not None]
    all_pass = all(verdicts) if verdicts else False
    pass_count = sum(1 for v in verdicts if v)
    total = len(verdicts)

    if all_pass:
        lines.append(f"  [TARGET] 五层全部通过 ({pass_count}/{total}) -> 纳入观察池")
    else:
        lines.append(f"  [!] {pass_count}/{total}层通过 -> 不满足入场条件")

    # 止损价
    if 'kline' in results and results['kline'].get('daily_close'):
        close = results['kline']['daily_close']
        lines.append(f"  止损参考: -3%={close*0.97:.2f} | -5%={close*0.95:.2f} | -8%={close*0.92:.2f}")

    return '\n'.join(lines)
```

## 输出格式（Telegram纯文本）

用户偏好：纯文本对齐，用 `===` 或 `---` 做分隔线。不要markdown管道表格，不要Unicode制表符框。实际输出时用emoji替换上方占位符：

- [OK] -> ✅
- [X] -> ❌
- [?] -> ❓
- [TARGET] -> 🎯
- [!] -> ⚠️

示例输出：
```
五层选股分析：301389
═══════════════════════════
  ✅ 第0层 大盘: 上证4010 >MA5(3998) >MA10(3985) 可操作
  ✅ 第1层 量价: 放量加速涨初段 量比1.7x 5日+6.2% RSI63.9
  ✅ 第2层 资金: 主力净流入 近5日+3.96亿
  ✅ 第3层 散户: 散户减少-40.88（筹码集中->主力吸筹）
  ✅ 第4层 筹码: 集中度90=19.7 获利比93% VWAP=68.3(+36.3%)
  ✅ 第5层 K线: 日PASS 周PASS 月PASS
═══════════════════════════
  🎯 五层全部通过 (6/6) -> 纳入观察池
  止损参考: -3%=90.50 | -5%=88.63 | -8%=85.83
```

## 自选股横向对比评分

触发词：「横向对比」「我的自选股打分」「给这些股票打分」「对比这几只」

用户给出自选股列表（截图或文字），用五层框架逐只打分并排名。

### 执行步骤

**Step 1**: OCR/读取自选股列表，提取代码+名称+截图中的散户数量等数据。

**Step 2**: 并行拉取数据：
- **K线层（L1+L5）**: 本地K线缓存算均线排列/RSI/MACD/量比/VWAP/周月趋势
- **资金面+散户+筹码（L2+L3+L4）**: thsdk问财批量查（每只sleep 2s）

```python
# 批量问财查询模板（一次查全5项）
ths.wencai_nlp(f"{code} 近5日主力资金净流入 近20日主力资金净流入 dde散户数量 集中度90 收盘获利 主力买入金额")
```

**Step 3**: 逐只五层判定 ✅/❌，统计通过层数。

**Step 4**: 输出格式 — 逐只卡片块（含每层判定+关键数据+止损参考），底部加排名汇总表。

### 输出格式示例

```
🥇 002167 东方锆业 @14.20 — 5/5 ✅
L1 ✅ 量比1.3x RSI60 MACD金叉 5日+4.0%
L2 ✅ 主力5日+1.25亿 20日+2.41亿
L3 ✅ 散户-133.0
L4 ✅ C90=7.45 获利91.5%
L5 ✅ 均4/4 周向上 月向上
止损-3%=13.77
───────────────────────────
（逐只列出...）
───────────────────────────

排名  代码    名称    分数  核心信号
1    002167 东方锆业 5/5  筹码极集中+金叉
...
```

### 注意事项
- 问财批量查询可能对大票（如比亚迪/特变电工）返回空数据，需换关键词重试
- 截图中的散户数量数据可直接使用，无需重复查询
- 横向对比的核心价值在于发现"同分但风险不同"的票（如VWAP偏离过大=追高风险）

## 盘感快速选股（轻量预筛）

**触发词：** 「盘感选股」「快速扫一下」「今天有什么票」「全市场快筛」

纯本地K线缓存驱动，无需任何API调用。30秒扫完全市场5317只，输出评分≥50的候选。

**用法：**
```bash
cd ~/oddindicators && python3 ~/.hermes/skills/stock-screening/five-layer-stock-picking/scripts/gut_feel_scan.py
```
脚本：`scripts/gut_feel_scan.py`（可独立运行，接受参数：top_n [out_file]）

**评分维度（满分100）：**
多头排列+30 | 站上3+均线+15 | 量比1.0-2.5甜点+20 | RSI40-70+15 | 5日涨幅0-15%+15 | MACD DIF>0+10 | 周线向上+5 | 月线向上+5

**扣分项：** 量比>2.5暴量-10 | RSI>80超买-15 | 5日涨幅>15%-5 | DIF<0-5 | 周线向下-10

**后续流程：** 盘感快筛给出技术面候选TOP15→用问财补查资金面+散户+筹码→按五层框架做最终判定。

⚠️ 盘感满分≠五层通过。满分只代表技术面好看，资金面/散户/筹码可能有问题（如散户暴增=派发）。必须补查L2/L3/L4。

## 完整五层批量扫描（盘感+五层）

**触发词：** 「五层选股」「全市场五层扫描」「五层V3」

**流程：** 盘感快筛→TOP15候选→逐只五层全验证→按通过层数排名

**用法：**
```bash
cd ~/oddindicators && bash -i -c 'env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY python3 ~/.hermes/skills/stock-screening/five-layer-stock-picking/scripts/five_layer_full_scan.py'
```

脚本：`scripts/five_layer_full_scan.py`（自动完成大盘检查→盘感快筛→五层逐只验证）

### thsdk单次查询拿多项L2+L3+L4

```python
# 一次查询同时获取资金面+散户+筹码，减少API调用
r = ths.wencai_nlp(f"{code} {name} 近5日主力资金净流入 dde散户数量 集中度90 收盘获利")
time.sleep(1.5)  # 限频保护，1.5s最安全

if r and r.data:
    item = r.data[0]
    for k, v in item.items():
        if '散户' in k: retail_val = float(v)
        elif '集中度90' in k: c90 = float(v)
        elif '获利' in k: profit_ratio = float(v)
```

注意：thsdk问财不一定返回主力流入字段，需降级到东财API补查L2资金面。

### 市场阶段信号解读

**当所有候选都卡在同一层时，是市场阶段信号，不是个股问题：**

- **全市场月线↓（L5月线全部失败）** = 当前处于周线反弹阶段，月线尚未转头。4/5通过的票应标记为"月线待翻头"观察池，而非直接放弃
- **全市场RSI>75** = 整体过热，等回调
- **全市场主力流出** = 系统性风险，空仓

**实战案例（2026-06-25）：** 5317只全扫→950候选→TOP15→0只全通过，全部卡L5月线↓。Top3(4/5): 002600领益智造 / 603386骏亚科技 / 600630龙头股份。

### numpy bool JSON序列化问题

**症状：** `json.dump()` 报 `TypeError: Object of type bool_ is not JSON serializable`
**根因：** numpy的 `bool_` 类型不是Python原生bool，json模块不认识。
**修复：** 用 `default=str` 或显式转 `bool(v)` / `float(v)`。

```python
# 方法1：default handler
json.dump(data, f, default=str)

# 方法2：显式转换（推荐，类型可控）
result['retail'] = float(retail_val) if retail_val is not None else None
result['prime_5d'] = float(prime_inflow_5d) if prime_inflow_5d is not None else None
```

## 批量筛选流程（交叉验证）

用户说「筛选可能买入的股票」时，跑以下流程：

### Step 1：大盘检查（前置）
先拉上证MA5/MA10。**空头（双线下方）→ 直接说"空仓"，不跑后续。** 不浪费用户时间。

**推荐：直接用诊断闸门模块**（覆盖4大指数+软硬规则+崩盘检测）：
```bash
cd ~/oddindicators && python3 scripts/diagnostic_gate.py
# 输出GREEN/YELLOW/RED，RED时直接返回空仓，不执行后续步骤
```

#### 手工查询（备用）

### Step 2：三路并行采集候选池

**A路：V9.1技术面扫描**
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/buy_scanner_v9.py full
```
提取 ★★★ 和 ★★ 候选代码。

**B路：问财三轮NLP查询**（via thsdk `bash -i -c`）
1. `近5日主力资金净流入大于0，dde散户数量小于0，非ST，非停牌，今日涨跌幅大于0，流通市值大于30亿小于200亿，按近5日主力资金净流入从大到小排序`
2. `今日突破20日均线，近5日主力资金净流入大于0，dde散户数量小于0，量比大于1，非ST，非停牌，流通市值大于30亿，按近5日主力资金净流入从大到小排序`
3. `集中度90小于15，收盘获利大于70，近5日主力资金净流入大于0，dde散户数量小于0，非ST，非停牌，流通市值大于30亿，按近5日主力资金净流入从大到小排序`

**C路：取A∩B的交集** — 三个数据源都指向的票优先级最高。

### Step 3：对交集候选逐只跑五层
用本地K线缓存算第1/5层，问财查第2/3/4层。每层判定 ✅/❌。

### Step 4：冷总结
- 列出每只票的通过层数和原始数据
- 先说结论（几只通过，为什么不通过）
- **大盘空头时，即使五层全通过也要标注"空头不开仓"**
- 止损参考价一并给出（-3%/-5%/-8%三档）
- **散户数据需特别标注：散户暴增(>+20)是派发信号，必须在报告中用⚠️醒目标出**
- **主力资金为负的票单独标注排除原因，如"主力5日-16.79亿=大规模出货"**

### 市场阶段信号
- 当所有候选都卡在同一层（如全部L5月线↓），说明是市场整体阶段信号，不是个股问题
- 4/5通过的票（仅差月线）标记为"月线待翻头观察池"，比直接放弃更有价值
- 在报告中明确说明：`0只全通过 ≠ 体系失效，是当前周线反弹但月线未确认的正常结果`

### 已知陷阱
- Python 3.14 f-string不允许嵌套表达式（如 `f"{'='*60}"` 报SyntaxError），用变量提前赋值
- thsdk连续查询间隔至少 `time.sleep(2)`，第一次连接超时重试即可
- 问财返回的散户数量/集中度字段名含日期后缀如 `[20260612]`，用前缀匹配

### 批量筛选脚本
K线层面（第1/5层）的批量分析可调用打包脚本：
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
  python3 ~/.hermes/skills/stock-screening/five-layer-stock-picking/scripts/five_layer_scan.py 002428 002297 300131
```
资金面/散户/筹码（第2/3/4层）需通过thsdk问财查询另行补充。

### 主力进散户出全市场扫描（2026-06-25实战验证）

**触发词：** 「主力在进散户在出的股票」「主力进散户出」「找主力吸筹的票」

**方法：** 问财NLP全市场筛选 + 本地K线交叉验证 + 多维评分排序。

```python
# 问财NLP一次查询主力进+散户出全市场
r = ths.wencai_nlp("今日dde散户数量小于0，近5日主力资金净流入，非ST，非停牌，流通市值大于30亿，按近5日主力资金净流入从大到小排序")
time.sleep(2)  # 全市场查询数据量大，多等一会

# 字段提取⚠️必须排除含'排名'的伪字段！
for item in r.data:
    name = item.get('股票简称', item.get('股票名称', ''))
    code_raw = item.get('股票代码', '')
    code = ''.join(c for c in code_raw if c.isdigit())[:6]
    
    # 主力资金流向字段提取（排除排名类伪字段）
    main_flow = 0
    for k, v in item.items():
        if '主力资金流向' in k and '排名' not in k:
            main_flow = float(v) / 1e8  # 元→亿元
            break
    
    # 散户数量提取
    retail = None
    for k, v in item.items():
        if 'dde散户数量' in k:
            retail = float(v)
            break
```

**⚠️ 字段名碰撞陷阱（关键！）：** 问财返回的dict中，`'主力资金流向' in k` 会同时匹配：
- `主力资金流向[20260625]` — 实际金额（元）
- `主力资金流向排名[20260625]` — 排名字符串
- `主力资金流向排名基数[20260625]` — 总股票数（如5536）

如果`排名基数`先被迭代到，`float(5536)/1e8 = 0.00005336亿`，导致所有股票主力流入显示0.00亿。
**必须用排除条件：** `'主力资金流向' in k and '排名' not in k`

**评分维度（60分制）：** 主力流入金额(+40) + 5日涨幅在甜点区0-15%(+15) + RSI40-70(+10) + 多头排列(+10) + 扣分(RSI>80扣15, 5日>15%扣10)

**实战结果（2026-06-25）：** 问财返回781只，80只有效主力流入，73只≥60分。TOP5: 东方财富100分(+18.14亿/-181.8%) | TCL科技95分(+14.64亿/-152.8%) | 澜起科技95分(+11.62亿/-592.1%) | 鹏鼎控股95分(+9.15亿/-34.8%) | 新恒汇93分(+1.90亿/-17.3%)

**排除标准：** 5日涨>15%过热追高（长江证券+15.8%排除）、5日跌>10%破位（德福科技-15.1%排除）、RSI>80超热（宗申动力83排除）

实战案例参见 `references/batch-screening-example.md`（含完整交叉验证流程、淘汰标准、自选股横向对比模板）。

### 双维度选股：超跌反弹 + 主力进散户出（2026-06-25实战验证）

**触发词：** 「双维度选股」「两个维度筛选」「超跌反弹+主力吸筹」「交叉维度」

**核心逻辑：** 从两个独立维度分别筛选候选，取交集后跑五模型验证。两个维度覆盖不同市场状态：
- **维度A（超跌反弹）**：量价甜点区(RSI40-70+5日涨<15%+量比1.5-2.5)+多头排列+评分≥60
- **维度B（主力进散户出）**：近5日主力净流入为正+dde散户数量为负+流通市值>30亿

**方法：** 两个维度独立扫描，交集候选跑五模型(GARCH+HMM+Kelly+PCA+量价背离)，HMM状态决定最终可交易性。

```python
# 维度A：超跌反弹（盘感快筛评分≥60）
# 维度B：主力进散户出（问财NLP+评分≥60）
# A∩B → 五模型验证

# 五模型关键解读：
# - HMM state=1（上涨态）→ Kelly乘数正常，可交易
# - HMM state=2（震荡态）→ Kelly乘数×0.3，观望
# - HMM state=0（下跌态）→ Kelly≈0，不碰
# - PCA+HMM方向一致 → 加分
# - PCA+HMM方向矛盾 → 扣15分
```

**⚠️ 超跌≠反弹关键教训（2026-06-25五模型实战验证）：**
超跌反弹维度（维度A）TOP10全部跑五模型后**全军覆没**——8只HMM=0（下跌态）、0只HMM=1（上涨态）。
原因：**"超跌"只说明跌得多，不代表跌到底了**。HMM=0说明市场隐含状态仍是下跌趋势，没有转折信号。

**规则：** 超跌反弹候选必须过五模型HMM门——HMM=0无论RSI多低、回撤多深都不碰。不要因为"跌了20%应该反弹了"就给超跌票开后门。

**主力进散户出维度更可靠：** 维度B TOP10中5只HMM=1（上涨态），比例远高于维度A。原因：主力真金白银买入+散户洗出=真实筹码转移，比纯技术面超跌更有预测力。

**实战经验：**
- 双维度交集通常只有几只到十几只，大幅减少五模型计算量
- 单维度高分股票在另一维度可能不通过（如超跌反弹票可能散户在增/主力在出）
- 五模型HMM状态是最终过滤门：HMM=0无论其他指标多好都不交易
- 评分≥75为🔥强信号，60-74为✅可关注，45-59为⚠️需谨慎

### 五模型输出格式（用户偏好）

用户要求持仓五模型输出固定格式：
```
代码 | 名称 | 评分 | HMM | Kelly | PCA | 量价
─────────────────────────────────────────────
688093 | 世华科技 | 65 | 1(涨) | 2.1% | 向上 | 健康蓄势

代码 | 名称 | 止损 | 止盈 | 移止
──────────────────────────────
688093 | 世华科技 | -3%=28.17 | +15%=34.09 | 破MA20

评级: ✅ ≥60（可关注）
```

## 数据源优先级

- 第0层 大盘：诊断闸门 `diagnostic_gate.py`（4大指数+软硬规则）或腾讯行情API（备用）
- 第1层 量价：本地K线缓存 `~/oddindicators/data/klines_cache/{code}.json`（**推荐用 `data_degradation.get_klines()` 统一降级接口**）
- 第2层 资金：用户APP截图 > 问财NLP > 东财datacenter（东财可能延迟/失真）
- 第3层 散户：问财NLP via thsdk（DDE散户数量指标）
- 第4层 筹码：问财NLP（集中度90/获利比）+ 本地VWAP估算
- 第5层 K线：本地K线缓存（日/周/月三周期）

### 统一数据降级接口

```python
from data_degradation import get_klines
# 替代原始 load_klines()，自动降级：
# 本地缓存 → 腾讯实时 → 新浪K线 → mootdx → akshare
klines = get_klines(code='000001', days=120)
```

## thsdk调用注意

- 必须用 `bash -i -c 'python3 script.py'` 加载~/.bashrc中的THS环境变量
- 限频250ms/次，实测每次调用前 `time.sleep(1.5)` 最安全（1s偶有触发限频）
- 连续调用报"兄弟,太快啦!!!" = 需要增加间隔
- 返回Response对象，`.df`是pandas DataFrame（**优先用**，比`.data`更方便），`.data`是`list[dict]`
- dict key是中文+方括号日期，如 `dde散户数量[20260612]`
- **Python脚本内清代理**：`for k in ['HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy']: os.environ.pop(k, None)`
- **精准字段查询**：`dde大单净量[20260625]`（带日期方括号比自然语言更可靠），`dde散户数量`（不带日期返回多日趋势）
- **Response.df是pandas DataFrame**：用`r.df.to_string()`快速查看，`r.df.iterrows()`遍历行，避免dict key迭代样板代码

## 与其他选股技能的关系

- **stock-screening（V9.1扫描器）**：量化评分+回测体系，侧重技术面。本技能的五层筛选流程中Step 2 A路直接调用V9.1扫描器作为候选池之一。两者互补：V9.1给技术面候选，五层做多维验证
- **quant-volatility-trading**：五模型量化增强（GARCH/HMM/Kelly/PCA/量价），可作为本技能第5层的深度增强
- **top-trader-strategy**：游资短线策略，与本技能的长线逻辑互补
- **retail-flee-institutional-buy**：散户出逃+主力吸筹筛选，与本技能第2+3层逻辑一致

## AI行为准则（重要）

### 尊重用户的数据驱动判断
当用户基于五层数据做出判断时（如"筹码集中度+主力流入+散户减少=即将启动"），**不要将其贬低为"感觉"或"情绪"**。用户是经验丰富的交易者，他的判断有数据支撑。

正确的做法：
- 如果数据确实支持用户的结论，承认它，不要因为"防止追高"而否定有据可依的判断
- 仍可以指出风险（PE过高、前高压力、止损空间窄），但不要说"你是手痒了"或"这是FOMO"
- 错误示范：用户说"我觉得要涨停了"，AI回复"你觉得不是数据告诉你，你在给追高找理由"——这会让用户觉得AI在居高临下说教
- 正确示范：用户说"筹码集中要启动了"，AI回复"数据确实支持：C90=7.45+主力+2.41亿+散户-133。但前高14.73只有3.7%空间，你打算什么价位买？止损设在哪？"

### 冷酷≠说教
纪律提醒要精准、简短、一刀见血。不是长篇大论讲心态课。用户知道自己的问题，不需要AI重复教训。一两句话点到即止，然后回到数据。

## 已知陷阱

### K线缓存必须多节点同步
**实战教训（2026-06-14）：** 台式机K线缓存比T490少了一天（06-11 vs 06-12），导致：
- 台式机判定大盘空头（上证3987 < MA5 < MA10）
- T490判定大盘多头（上证4031 > MA5 > MA10）
- 两台机器跑出完全不同的候选池，用户质疑"为什么结果不一样"

**规则：** 每次跑扫描前，先验证本地缓存最新日期：
```bash
python3 -c "import json; d=json.load(open('~/oddindicators/data/klines_cache/000001.json')); print(d['klines'][-1]['date'])"
```
如果日期不是最新交易日，从T490同步：
```bash
rsync -avz t490:~/oddindicators/data/klines_cache/ ~/oddindicators/data/klines_cache/
```
同步后用MD5抽样验证：
```bash
for code in 000001 002428 688711; do
  d=$(md5sum ~/oddindicators/data/klines_cache/${code}.json | awk '{print $1}')
  t=$(ssh t490 "md5sum ~/oddindicators/data/klines_cache/${code}.json | awk '{print \$1}'")
  [ "$d" = "$t" ] && echo "$code ✅" || echo "$code ❌"
done
```

### Python f-string嵌套语法（反复踩坑）
**在terminal heredoc中写Python时，f-string不能嵌套引号表达式：**
```python
# ❌ 报错 SyntaxError
print(f"  周{'向上' if wk_trend else '向下'} 月{'向上' if mo_trend else '向下'}")

# ✅ 正确：提前赋值给变量
wk_s = "向上" if wk_trend else "向下"
mo_s = "向上" if mo_trend else "向下"
print(f"  周{wk_s} 月{mo_s}")

# ❌ 报错：f-string中嵌套字符串拼接
print(f"  {chg:+.1f%' if pd.notna(chg) else '':>7}")

# ✅ 正确：用变量
chg_str = f"{chg:+.1f}%" if pd.notna(chg) else ""
print(f"  {chg_str:>7}")
```

### thsdk tick_super_level1市场代码格式（踩坑2026-06-25）
**症状：** `tick_super_level1` 报错"证券代码必须为4位市场代码 + 6位数字代码"。
**根因：** 该API需要特定格式的10位市场代码，但常见格式均不生效：
- `603386`（6位）→ 报错
- `1.SH603386`（9位）→ 报错
- `0.SZ300786`（9位）→ 报错

**正确做法：** 不要用 `tick_super_level1` 获取价格。直接从本地K线缓存最后一条取close：
```python
price = df.iloc[-1]['close']  # load_klines()返回的DataFrame
```
或盘中用腾讯行情API（免费不封IP）：
```python
import urllib.request
url = f'https://qt.gtimg.cn/q=sh{code}'  # 或 sz{code}
data = urllib.request.urlopen(url).read().decode('gbk').split('~')
price = float(data[3])
```

**thsdk有效API列表（dir(t)）：** `tick_super_level1`, `tick_level1`, `min_snapshot`, `depth`, `klines`, `intraday_data`, `wencai_nlp`, `wencai_base`, `big_order_flow`, `block`, `market_data_cn` 等。获取价格优先用腾讯API或本地缓存，thsdk主要用于问财NLP查询。

### thsdk问财查询大盘股可能返回空
**实战教训：** 比亚迪(002594)、特变电工(600089) 用标准查询格式返回空数据。解决方法：
1. 换查询词：`f"{code}主力资金净流入散户数量筹码集中度获利比例"`（去掉空格和具体字段名）
2. 或用中文名查询：`"特变电工 资金 散户 筹码"`
3. thsdk连接超时(-6错误)时，增加`time.sleep(2)`后重试，第二次通常成功

### thsdk周末/非交易日返回空数据
**实战教训（2026-06-14周末）：** `ths.big_order_flow()` 和 `ths.wencai_nlp()` 在非交易日（周末/节假日）返回空数据（`result.data` 为空或 None），不是连接问题。重试无效。

**周末降级方案：** L1（量价）和 L5（K线趋势）可完全用本地K线缓存计算（不依赖任何API）。L2/L3/L4（资金面/散户/筹码）标注"⚠️ 周末数据不可用，待开盘后补查"，给出L1/L5结果+待验证项清单。

```python
# 周末先用本地K线缓存跑L1+L5，标注L2/L3/L4待查
# 不要在周末尝试反复调用thsdk API获取资金面数据——必然返回空
```

### V9.1扫描器★★★候选 ≠ 五层通过
**实战教训（2026-06-14）：** V9.1扫描器输出的★★★候选（如方正科技/胜蓝股份等10只），全部未通过五层L1判定。原因：扫描器捕捉的是"放量破MA20 + KDJ金叉"的技术反弹信号，但此时均线仍为空头排列（MA5 < MA10 < MA20），**尚未形成多头排列**。

**规则：** V9.1 ★★★只是技术面候选池，**必须经过五层逐层验证才能给最终判定**。不能因为扫描器给了高分就直接说"五层全通过"。扫描器的"评分"和五层的"通过/不通过"是两个独立体系。

### 东财API资金数据可能严重失真
2026-06-13实战案例：隆扬电子(301389) 东财返回主力净流出-0.38亿，同花顺实际+1.03亿。完全相反。
规则：当用户提供APP截图数据时，以用户数据为准。

### 本地K线缓存字段不一致
- 旧格式：`vol`（手数）+ `amount`（元）
- 新格式：`volume`（股数），无 `amount`
- 读取时必须兼容两种（见load_klines函数）

### 代理环境变量
- 东财API需走代理（clash 7890）或 `env -u` 清代理直连
- thsdk必须清代理
- `env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY`

### 北交所停牌/退市股klines为空数组（踩坑2026-06-25）
**症状：** 全市场扫描时 `KeyError: 'klines'` 或 `d['klines']` 直接访问报错。
**根因：** 北交所920xxx系列停牌/退市股的JSON缓存结构是 `{"code":"920527","klines":[],...}`——有`klines`键但数组为空。
**修复：** 用 `d.get('klines', [])` 替代 `d['klines']`，且空数组时返回 `None` 跳过。
**实战数据：** 5317只股票中334只（6.3%）为空klines，全部是北交所920xxx系列。Sina API对这些股票无新数据，无需补齐。

### 五层扫描脚本中L5返回dict形状不一致（踩坑2026-06-25）
**症状：** `KeyError: 'signal'` — 扫描脚本在打印结果汇总时访问 `l5['signal']` 崩溃。
**根因：** `analyze_l5_kline()` 返回 `{ok, daily, weekly, monthly, daily_above, close}`，没有 `signal` 键。而 L1-L4 的分析函数都返回 `signal` 键。
**修复：** 统一用安全访问，L5的signal从 `daily`/`weekly`/`monthly` 字段拼出来：
```python
def _layer_sig(l):
    return l.get('signal', f"{l.get('daily','')} 周{l.get('weekly','')} 月{l.get('monthly','')}") if l else '无数据'
print(f"  L5K线: {_layer_sig(l5)}")
```
**规则：** 写五层聚合脚本时，所有层的结果打印/汇总代码必须用 `.get()` 安全访问，不要直接用 `l['signal']`。

### 本地JSON缓存无顶层name字段，批量扫描结果缺少股票名称（2026-06-25）
**症状：** 全市场量化扫描产出TOP15候选列表，但所有条目的name为空或代码本身。
**根因：** 扫描脚本从本地JSON缓存读取K线做技术分析时，只提取了klines数组的close/volume等字段，没有把JSON顶层的`d["name"]`带出。JSON结构为 `{code, name, klines:[...]}`。
**修复：** 扫描循环中显式提取name并写入结果：
```python
with open(os.path.join(CACHE_DIR, fname)) as f:
    d = json.load(f)
name = d.get("name", fname.replace(".json",""))  # 必须在加载时取name
# ... 后续分析用 name 而不是 code
result = {"code": code, "name": name, "score": score, ...}
```
**注意：** 北交所920xxx的JSON中name字段可能是代码本身而非股票名称（因为是停牌/退市股），但这不影响——这些股票klines为空数组已被跳过。

### 本地JSON缓存无顶层price字段，扫描脚本price显示0（2026-06-25）
**症状：** 五层扫描结果中所有股票price=0。
**根因：** 本地K线缓存JSON结构为 `{code, name, klines: [{date,open,high,low,close,volume,...},...]}`，顶层没有price字段。扫描脚本从JSON顶层取price时得到undefined/0。
**修复：** 从klines最后一条取close：
```python
price = round(df.iloc[-1]['close'], 2) if df is not None else 0
```

## K线图输出（分析可视化）

全面分析/五层选股完成后，可生成PA Agent风格K线图发送给用户：

```bash
# 快速出图（5-10秒，仅K线+MA线）
cd ~/projects/PA-agent && python3 tools/render_chart.py 600519 -n 70

# 完整PA分析+出图（含AI决策线+支撑阻力位）
cd ~/projects/PA-agent && python3 tools/cli_analyze.py 600519 -n 30 --chart
```

脚本输出PNG绝对路径，用`MEDIA:`发送。详见`pa-agent-cli`技能。

### MySQL GROUP BY全表扫描超时（树莓派同步2026-06-25）
**症状：** `daily_sync.py` 的 `sync_klines_incremental()` 用 `GROUP BY code` 在1563万行kline_daily表上超时。
**根因：** 复合主键是 `(code, trade_date)`，无单独 `code` 索引，导致GROUP BY做全表扫描。
**修复：** 改用文件修改时间(mtime)筛选替代SQL GROUP BY——只同步最近2天修改过的本地JSON文件对应的股票。
```python
# 用文件mtime替代SQL GROUP BY
import os, time
cutoff = time.time() - 2 * 86400  # 最近2天
for f in os.listdir(cache_dir):
    if f.endswith('.json') and os.path.getmtime(os.path.join(cache_dir, f)) > cutoff:
        sync_to_mysql(f.replace('.json', ''))
```
**实战：** 144只股票416行成功同步，耗时<30秒。原始GROUP BY方案在3分钟内未返回。
