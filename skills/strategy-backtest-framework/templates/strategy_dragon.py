#!/usr/bin/env python3
"""
龙脊线(MA20)策略 — 模板
=====================
选股: 主板+非ST+上市>60天+周量增>7%+3日涨0-17%+换手>3%
排序: 龙脊线百分比由近到远(越接近MA20越优先)
交易: 满仓2只,15%启动移动止盈(回落0.1%),止损-9%

⚠️ 教训: 0.1% trailing stop在日K线无法精确执行(日内波动远大于0.1%)
   同花顺可能有分钟/TICK回测才能实现。日K回测建议≥1%。
   实测(2025-01~2026-06): -22.57%, 仅49笔交易, 37%触发止损
"""

# 结构与 strategy_weekvol.py 相同，关键差异：
# 1. is_main_board() 过滤: code.startswith(('60','00'))
# 2. 选股条件: week_vol_growth > 7%, chg3 > 0 and < 17, turnover > 3%
# 3. 排序: abs(dragon_pct) 从小到大 (dragon_pct = (close - ma20) / ma20 * 100)
# 4. 止盈: TAKE_PROFIT_TRIGGER=0.15, TRAILING_STOP=0.001 (太紧！)
# 5. 止损: STOP_LOSS=-0.09
# 6. MAX_HOLD_DAYS=20 (无固定短持期)
#
# 完整代码见 ~/oddindicators/scripts/strategy_dragon.py
#
# 使用时复制完整脚本并修改参数。关键调参建议：
# - TRAILING_STOP: 日K回测改为0.02-0.03
# - 增加条件: 总市值范围、价格范围等缩小候选池
