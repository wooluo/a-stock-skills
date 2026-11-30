# 国家队ETF资金动态 Skill

追踪中央汇金/证金「国家队」宽基 ETF 资金动向的 agent 技能。

- 数据源: https://wangwang-etf.com （公开数据聚合站）
- 分析框架: 借鉴 [UZI-Skill](https://github.com/wbh604/UZI-Skill) 的两段式工作流
  （脚本骨架分 + agent 定性闭环）与评委团机制
- 依赖: 纯 Python 3.10+ 标准库，零第三方依赖

## 结构

```
SKILL.md              # agent 工作流（两段式 + 硬性门控）
scripts/wwfetch.py    # 数据采集层（CLI + 库）
scripts/compute_signals.py  # 8维骨架分 + 图表数据序列
scripts/charts.py     # 纯Python内联SVG图表渲染器（融合图/柱状/雷达/环形）
scripts/assemble_report.py  # 报告组装（闭环合并 agent_analysis.json，MD+HTML仪表盘）
references/           # API契约 / 分析方法论 / 报告模板
personas/             # 5 个评委角色 YAML
```

## 三步跑通

```bash
cd scripts
python3 compute_signals.py --index hs300        # Stage 1
# … agent 分析，写 .cache/ww/agent_analysis_hs300.json …
python3 assemble_report.py --index hs300 --html # Stage 2 → reports/
```

> 免责声明：ETF 份额≠国家队持仓，仅为代理指标；披露数据滞后约一季度；
> 本工具仅做公开数据研究，不构成投资建议。
