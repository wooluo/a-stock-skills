#!/usr/bin/env python3
"""五层选股完整批量扫描：大盘→盘感初筛→五层逐只验证

流程：
  1. 大盘趋势检查（上证 vs MA5/MA10）
  2. 盘感快筛出TOP15候选（纯本地K线，30秒）
  3. 逐只跑五层：L1量价 + L5K线(本地) + L2资金 + L3散户 + L4筹码(thsdk/东财降级)
  4. 按通过层数排序输出

用法：
  cd ~/oddindicators && bash -i -c 'env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY python3 ~/.hermes/skills/stock-screening/five-layer-stock-picking/scripts/five_layer_full_scan.py'

输出：
  - stdout: 完整五层分析报告
  - /tmp/five_layer_v3_results.json: 结构化结果

已知问题：
  - thsdk单次查询最多覆盖L2/L3/L4三项，字段名含日期后缀需前缀匹配
  - 东财API降级时资金数据可能延迟/失真
  - numpy bool不能直接json.dump，需显式转Python bool
  - 月线判定用近3月收盘对比，滞后性较大，全市场月线↓=市场阶段信号而非个股问题
"""
