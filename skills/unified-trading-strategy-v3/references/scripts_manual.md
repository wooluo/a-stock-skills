# V3脚本使用手册

## daily_screen_v3.py — 每日收盘选股

```bash
cd ~/oddindicators && env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
  python3 scripts/daily_screen_v3.py [--date YYYY-MM-DD]
```

不指定日期则用K线缓存最新交易日。

输出内容:
- 大盘4MA过滤结果(通过/不通过+MA数值)
- T2甜点区候选(80-89分, 最多5只)
- 过热区列表(90+分, 最多3只)
- 持仓监控(止盈止损+趋势)
- 明日买入计划(价格阈值+时段)

文件输出:
- ~/oddindicators/data/signals/v3_signal_YYYY-MM-DD.json (归档)
- ~/oddindicators/data/signals/v3_latest.json (最新)

## morning_check_v3.py — 9:27早盘校正

```bash
cd ~/oddindicators && env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
  python3 scripts/morning_check_v3.py
```

必须在交易日上午9:25集合竞价结束后运行(9:27~9:30)。

逻辑:
1. 读取 v3_latest.json
2. market_ok=false → 直接输出"空仓"
3. t2_pick为空 → "无选股"
4. 腾讯API获取开盘价 → 计算跳空%
5. 判定:
   - gap > +3% → DEFER (等14:40)
   - gap < -5% → CANCEL (取消)
   - 其他 → BUY (10:30前)
6. 输出风控价格(基于实际开盘价)

文件输出:
- ~/oddindicators/data/signals/v3_morning_correction.json

## afternoon_check_v3.py — 14:40尾盘提醒

```bash
cd ~/oddindicators && env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
  python3 scripts/afternoon_check_v3.py
```

必须在交易日下午14:40~14:50运行。

逻辑:
1. 读取 v3_latest.json + v3_morning_correction.json
2. 腾讯API获取实时行情
3. 根据 morning_action:
   - DEFER → 尾盘买入建议 (涨幅>5%放弃, 3~5%小仓, <3%正常买)
   - BUY → 盘中走势监控 (检查止盈激活/止损触发)
   - CANCEL → 确认不操作
4. 输出风控价格(基于当前价)

## backtest_unified_v3.py — 回测引擎

```bash
cd ~/oddindicators && env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
  python3 scripts/backtest_unified_v3.py
```

805行回测引擎, 支持:
- T0/T1/T2三策略联合回测
- 大盘4MA过滤
- 个股MA20/MA60过滤
- 买入时段模拟(10:30前/14:40后)
- 止盈用盘中low检测(peak×0.99卖出)
- T+1交易制度
- 10万本金

## 共通注意事项

- 所有脚本必须 env -u 清代理(腾讯API不走代理)
- K线缓存路径: ~/oddindicators/data/klines_cache/
- 波动率分层: ~/oddindicators/data/stock_volatility_tiers.json
- 持仓数据: ~/oddindicators/data/position.json
- 腾讯行情API: http://qt.gtimg.cn/q={sh|sz}{code}
