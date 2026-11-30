# 每日推荐回测系统

## 概述

每次盘前推演或盘中推荐时，将推荐记录写入 `~/.hermes/cron/recommendations_latest.json`。
cron job 在每个交易日 15:35 自动读取该文件，拉取收盘数据，生成回测报告推送至 Telegram。

## 架构

```
推荐(agent) → recommendations_latest.json → daily_backtest.sh(cron 15:35) → Telegram推送
```

### 文件位置

- **推荐记录**: `~/.hermes/cron/recommendations_latest.json`
- **回测脚本**: `~/.hermes/scripts/daily_backtest.sh`
- **cron job ID**: `1ca2331d4032` (name: "每日收盘回测")

## 推荐记录 JSON Schema

```json
{
  "date": "2026-06-04",
  "type": "盘前推演+持仓分析",
  "market_context": {
    "sh_index": 4057.78, "sh_chg": -0.64,
    "sz_index": 15661.57, "sz_chg": -0.27,
    "cyb_index": 4088.88, "cyb_chg": -0.83,
    "us_dow": -1.21, "us_nasdaq": -0.89, "us_spx": -0.74,
    "oil": 94.83, "gold": 4491.24
  },
  "holdings": [
    {
      "code": "000829", "name": "天音控股",
      "shares": 26800, "cost": 10.492,
      "close": 9.16, "pnl_pct": -12.7, "weight_pct": 38
    }
  ],
  "recommendations": [
    {
      "code": "000829", "name": "天音控股",
      "close": 9.16,
      "action": "反弹减仓",
      "action_detail": "9.50-9.70区间减1/4(约6700股)",
      "target_zone": [9.50, 9.70],
      "stop_loss": 8.80,
      "support": 8.36,
      "resistance": "MA20=9.70",
      "rsi": 30.4,
      "note": "短线多头但中期空头"
    }
  ],
  "key_levels": { "sh_support": 4051, "sh_resistance": 4080 }
}
```

**关键字段**：
- `target_zone`: [low, high] — 推荐操作的目标价格区间
- `stop_loss`: 止损价
- 回测脚本用 daily high/low 判断是否触及目标区间和止损

## mootdx 陷阱

### 指数代码导致 crash

`client.bars(symbol='000001', offset=130)` 拉上证指数 K 线时，mootdx 的 `to_data()` 会 crash：
```
ValueError: time data "10177-81-66 15:00" doesn't match format "%Y-%m-%d %H:%M"
```
原因：通达信指数K线返回的日期字段编码与个股不同，mootdx 解析乱码。

**解法**：用腾讯行情API获取指数现价，不用mootdx拉指数K线：

```python
import urllib.request, re
def get_index_qq(code):
    prefix = 'sh' if code.startswith('000') else 'sz'
    url = f'https://qt.gtimg.cn/q={prefix}{code}'
    req = urllib.request.Request(url)
    req.add_header('User-Agent', 'Mozilla/5.0')
    resp = urllib.request.urlopen(req, timeout=5)
    raw = resp.read().decode('gbk', 'ignore')
    m = re.search(r'"(.+)"', raw)
    if m:
        parts = m.group(1).split('~')
        if len(parts) > 35:
            return {
                'close': float(parts[3]),
                'chg': (float(parts[3])/float(parts[4]) - 1) * 100,
                'high': float(parts[33]),
                'low': float(parts[34])
            }
    return None
```

### mootdx 个股安全调用

个股K线也可能偶发 crash，必须用 `safe_bars()` 包裹：

```python
def safe_bars(code, offset=5):
    try:
        df = client.bars(symbol=code, frequency=9, offset=offset)
        if df is not None and len(df) > 0:
            return df
    except Exception:
        pass
    return None
```

### `datetime.date()` vs `datetime.date.today()`

在 cron 脚本中检测交易日时，`datetime.date()` 会报 `TypeError: function missing required argument 'year'`。
正确写法：`datetime.date.today().strftime('%Y-%m-%d')`。

## 回测脚本逻辑

`daily_backtest.sh` 结构：
1. 检查是否交易日（用 mootdx 拉上证K线，判断最新日期==今天）
2. 读取 `recommendations_latest.json`
3. 腾讯API拉大盘指数（避免mootdx指数crash）
4. mootdx 拉个股收盘数据（safe_bars包裹）
5. 对每条推荐：判断目标区间是否触及、止损是否触发
6. 计算假设执行盈亏
7. 输出 Telegram 格式报告

## 维护

- **更新推荐记录**：每次做盘前推演/盘中推荐时，覆写 `recommendations_latest.json`
- **调整 cron 时间**：`cronjob(action='update', job_id='1ca2331d4032', schedule='新时间')`
- **测试脚本**：`bash ~/.hermes/scripts/daily_backtest.sh`
