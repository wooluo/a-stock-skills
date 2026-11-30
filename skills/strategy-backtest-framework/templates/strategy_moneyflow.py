#!/usr/bin/env python3
"""
主力净流入策略 — 代理公式版
选股: 非ST + 资金净流入从大到小(代理: (close-open)*volume)
交易: 开盘买入, 持股4天, 持股6只单日买2只
止盈: ≥100%回落8% | 止损: ≤-50% | 满仓

⚠️ 本地无历史超大单数据，用代理公式。如有真实资金流向数据可替换。
⚠️ -50%止损和100%止盈在4天持股内从不触发，策略实质=买净流入最大的票持4天。
"""
# 完整脚本见 ~/oddindicators/scripts/strategy_moneyflow.py
# 核心模式: net_inflow = (close - open) * volume → 排序选股
