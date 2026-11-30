# 回测坑点与数据模式速查

## 致命坑点

### 1. 日期索引扫描窗口bug (2026-06-04发现)

**症状**: 回测只有5笔交易，全部集中在最近1个月
**原因**: 选股函数中搜当日K线用 `for i in range(len-1, max(len-30, -1), -1)`，
         只搜最近30天。历史日期(如2025-03-10)在300天前，全部漏掉。
**修复**: `build_date_index()` 建全量 `{date: idx}` 字典，O(1)查找

```python
# ❌ 错误 - 只搜最近30天
for i in range(len(klines)-1, max(len(klines)-30, -1), -1):
    if klines[i]['date'] == date: ...

# ✅ 正确 - 日期索引
date_idx = {code: {k['date']: i for i, k in enumerate(klines)} for code, klines in klines_map.items()}
idx = date_idx[code].get(date)
```

### 2. 移动止盈参数与K线频率不匹配

| trailing stop | 日K可行性 | 效果 |
|--------------|----------|------|
| 0.1% | ❌ 不可行 | 日内波动远大于0.1%，几乎当日就触发卖出 |
| 0.5% | ⚠️ 勉强 | 容易被洗出 |
| 1-2% | ✅ 合理 | 周量增策略用1%，实测+105% |
| 3-5% | ✅ 宽松 | 适合趋势型策略 |

**同花顺策略迁移注意**: 同花顺可能有分钟/TICK级回测引擎，0.1% trailing stop可行。
迁移到日K回测必须放宽，否则结果天差地别。

### 3. 换手率计算公式

```python
# 基本面缓存中 circ_mv 单位为亿元
circ_mv = fundamentals[code].get('circ_mv', total_mv)  # 流通市值(亿)
shares = circ_mv * 1e8 / close  # 流通股本(股)
turnover = volume / shares * 100  # 换手率(%)
```

**注意**: circ_mv是快照值(非每日更新)，大盘股准确度尚可，小盘股可能有偏差。
如需精确每日换手率，需从东财/同花顺API获取。

### 4. 基本面缓存不含指数

`fundamentals_cache/` 不含指数代码(如000001=上证指数)。
指数K线在`klines_cache/000001.json`中存在，但没有市值/换手率数据。
选股时用基本面codes做股票池，自然排除指数。

### 5. 周成交量增长率定义

"周" = 5个交易日（不是自然周）
```
本周均量 = avg(volume[idx-4 : idx+1])  # 含今日
上周均量 = avg(volume[idx-9 : idx-4])  # 上5日
增长率 = 本周均量 / 上周均量 - 1
```

### 6. 主板代码过滤

```python
def is_main_board(code):
    return code.startswith(('60', '00'))  # 沪市60+深市00(含002中小板)
    # 排除: 300创业板, 688科创板, 8/4北交所
```

## 缓存文件格式详解

### K线缓存 `klines_cache/{code}.json`
```json
{"code": "000048", "name": "京基智农", "fetched_at": "...", "count": 7410,
 "klines": [{"date": "1994-11-01", "open": 9.8, "high": 9.8, "low": 8.5, "close": 8.86, "volume": 9772900}]}
```
**⚠️ 读取时必须先取 `klines` 键**：`data['klines']` 而非直接遍历 `data`（3次翻车教训）。
安全加载：`klines = data if isinstance(data, list) else data.get('klines', [])`

### 量化缓存 `quant_cache/{code}.json`
```json
{
  "code": "000048", "name": "京基智农",
  "calculated_at": "2026-05-31 19:24:40",
  "kline_count": 7406, "kline_to": "2026-05-29",
  "tech": {
    "ma5": 12.95, "ma10": 13.48, "ma20": 14.12, "ma60": 16.67, "ma120": 16.25, "ma250": 16.28,
    "macd": {"dif": -0.84, "dea": -0.77, "macd": -0.14, "cross": "death"},
    "kdj": {"K": 8.43, "D": 12.34, "J": 0.6, "state": "oversold", "cross": null},
    "rsi": {"rsi6": 0.0, "rsi12": 18.32, "rsi24": 31.33, "state": "oversold"},
    "boll": {"upper": 15.72, "mid": 14.12, "lower": 12.52, "width": 22.66, "position": 0.6},
    "atr14": 0.49, "atr20": 0.5,
    "vol_ratio5": 1.16, "vol_ratio20": 0.81
  },
  "trend": {"short": "down", "mid": "down", "long": "down",
            "short_slope": -1.84, "mid_slope": -0.90, "long_slope": -0.81, "ma_align": "bearish"},
  "wyckoff": {"phase": "accumulation", "signals": ["bottom_consolidation","bullish_divergence"],
              "strength": 55, "vp_score": 30, "support": 12.43, "resistance": 15.34, "price_position": 0.0},
  "scores": {"vp_score": 30, "break_prob": 50, "signal_strength": -80, "composite": 28}
}
```

### 基本面缓存 `fundamentals_cache/{code}.json`
```json
{"code": "000048", "name": "京基智农", "price": 13.79, "change_pct": 9.97,
 "pe_ttm": -38.42, "pb": 1.95, "total_mv": 73.11, "circ_mv": 72.99,
 "fetched_at": "2026-06-01 13:54:05"}
```

### 持仓文件 `data/position.json`
```json
{
  "updated": "2026-06-05", "source": "用户截图",
  "account": {"total_assets": 647965, "total_market_value": 302656,
              "available_cash": 130387, "position_pct": 46.7,
              "floating_pnl": -28855, "daily_pnl": -7999, "daily_pnl_pct": -1.22},
  "positions": [{"code": "000048", "name": "京基智农", "shares": 21400, ...}]
}
```
**注意**：持仓文件由用户手动更新（截图录入），非自动同步。分析前检查 `updated` 日期。
已清仓的记录 `shares: 0` 保留在 positions 数组中。

## 数据规模

| 数据 | 数量 | 大小 |
|------|------|------|
| K线缓存 | 5296只 | 每只1000-8000根, 共~1.5GB |
| 基本面缓存 | 5272只 | ~1KB/只 |
| 量化缓存 | 5296只 | 含MA/RSI/MACD/KDJ/BOLL/Wyckoff |

全量回测(5296只×342交易日)运行时间: ~2-5分钟

## 性能优化

1. **日期索引**：O(1) vs O(n) 查找，5000只×300天加速100x+
2. **只加载基本面中有K线的股票**：5272→5260只
3. **选股时先做廉价过滤**(上市天数/ST/价格)，再做昂贵计算(换手率/周量增)
4. **KDJ等指标全序列预计算**：避免选股时逐日重复计算

## 止损滑点实测数据 (2026-06-04)

日K线回测止损滑点严重，收盘价已远超触发线：

| 设定止损 | 实际平均亏损 | 最差单笔 | 样本 |
|---------|------------|---------|------|
| -7% | -7.84% | -11.14% | 30笔(MA5策略) |
| -9% | -7.59%~-12.56% | -29.62% | 18笔(龙脊线)/56笔(MA5) |
| -10% | 未触发 | -28.40% | 0笔(净流入,4天不够) |
| -15% | -12.56% | -17.68% | 56笔(MA5强势) |

**结论**：日K回测中止损线是"理想值"，实际滑点2-20%。策略设计时止损线
应比目标值宽2-3个百分点，或依赖到期出场而非止损。

## 策略适用性经验法则

| 特征 | 适合日K回测 | 需要日内数据 |
|------|-----------|------------|
| 持股≥2天到期出场 | ✅ | |
| trailing stop ≥1% | ✅ | |
| trailing stop 0.1% | | ❌ 必须分钟/TICK |
| 涨停板打板 | | ❌ 需要实时盘口 |
| 主力超大单净流入排序 | ⚠️ 代理可用 | ✅ 更准 |
| MA金叉+KDJ | ✅ | |
