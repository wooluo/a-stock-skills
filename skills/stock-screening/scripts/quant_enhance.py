#!/usr/bin/env python3
"""
量化增强脚本：GARCH(动态止损) + Kelly(最优仓位) + HMM(市场状态)
基于 V7.1 + 盘感体系的三维增强

用法:
    python3 scripts/quant_enhance.py                       # 默认：持仓+Top5候选
    python3 scripts/quant_enhance.py --code 002465         # 单只股票
    python3 scripts/quant_enhance.py --code 002465,002456  # 多只
    python3 scripts/quant_enhance.py --all-candidates      # 全部 ★★★ 候选
    python3 scripts/quant_enhance.py --holdings            # 全部持仓
    python3 scripts/quant_enhance.py -v                    # 详细输出

依赖: numpy pandas scipy arch hmmlearn sklearn statsmodels
"""
# Full source at ~/oddindicators/scripts/quant_enhance.py
