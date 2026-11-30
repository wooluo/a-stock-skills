# 周K缓存生成、验证与树莓派同步（2026-08-22实战）

## 背景

用户问"日K周K都补全了么，补完同步到树莓派数据库"。调查发现：日K已有（5545/5566更新至08-21，
22只残留在停牌/退市），**周K此前不存在独立缓存**——从已审计日K重采样生成，再双源验证后同步。

## 1. 日K缓存结构约定（排查时踩过的坑）

- **`000001.json`＝上证指数占位**（回测引擎大盘裁判直接加载它），不是平安银行；
  **平安银行(sz000001)本身不在日K缓存中**。用代码查文件时记住这个占位。
- **`name`字段不可靠**：多数老文件 name＝代码本身（新浪增量更新不填名称）。
  ⛔ 不要按股票名称定位/审计缓存文件——按名称搜"平安银行""万科A"会得出"数据缺失"的假警报，
  按代码查全部在库（万科000002=3.08元✓、茅台600519=1272.83✓、宁德300750=391.15✓）。
- 完整性判定口径：5566文件中5545只终点=最新交易日(99.6%)即健康；13只止于2025-09-30=已退市，其余为真停牌。

## 2. 周K生成（`~/oddindicators/scripts/build_weekly_cache.py`）

聚合规则（与交易所周K一致）：
- 按 ISO 周 (year, week) 分组（`datetime.strptime(d,'%Y-%m-%d').isocalendar()[:2]`）
- open=本周首个交易日open；close=最后交易日close；high=max(high)；low=min(low)；volume=sum(volume)
- **bar日期=本周最后交易日**（行情软件惯例，茅台本周bar日期=2026-08-21周五）
- 输出 `~/oddindicators/data/klines_weekly_cache/{code}.json`，格式 `{code,name,klines:[...]}` 与日K一致
- 产出：5566只 / 340万根周bar / 301MB / 平均610bar每只；`_index.json` 带 `source:resampled_from_klines_cache_daily`
- 依赖日K已过审计四关卡——垃圾进垃圾出，先审计再重采样

## 3. 腾讯周K独立源验证

API：`https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={sym},week,,,{n}`
（sym 带前缀：sh600519/sz000002/sz300750/sh000001；无需代理）

⚠️ **字段序**：`[date, open, close, high, low, volume]` —— **close 在 high/low 前面**（第3位），
不是 OHLC 顺序。取值：`open=b[1], high=b[3], low=b[4], close=b[2], volume=b[5]`。
返回节点：`d['data'][sym]['week']`（或 `qfqweek`）。

⚠️ **volume单位**：腾讯=手，本地缓存=股 → 腾讯值×100=本地值，100倍差异**不是错误**。

验证方法：抽4只（大/中/小/指数各一），比对最新周bar的 date+OHLC 四项小数点后两位全等。
实战 4/4 通过（茅台1295.00/1308.88/1272.01/1272.83 分毫不差）。

## 4. 树莓派同步（<PI-IP>）

派上现状（2026-08-22）：`~/stock_data/klines_cache` 仅5433只（落后133只），无周K；
Redis 127.0.0.1:6379（密码 stock2026）有5705个key但**没有任何kline key**——
用户说的"数据库"实际指 `~/stock_data/` 文件库，同步目标=rsync文件。

同步纪律：
```bash
# 先 dry-run --stats 看差异，再实同步
rsync -a ~/oddindicators/data/klines_cache/ user@<PI-IP>:~/stock_data/klines_cache/
rsync -a ~/oddindicators/data/klines_weekly_cache/ user@<PI-IP>:~/stock_data/klines_weekly_cache/
```
- **⛔ 不带 --delete**：派上可能有独有文件（历史分析json、tag_backtest等），防误删
- 派磁盘充足（458G用了43%），301MB周K无压力；内存3.7G余1.4G，别在派上跑重计算
- 同步后验证：文件数（`ls | wc -l`）两端一致 + 抽查终点日期=最新交易日
- 注意：rsync 这类写远端命令会触发操作确认门；用户已授权通宵自主模式，但白天交互会话中
  若被拦，停下来向用户报告并请求"同步"确认，不要反复重试同一命令
