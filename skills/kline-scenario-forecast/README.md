# K线情景推演 Skill

把"历史真实K线 + 三情景概率路径"推演图做成可复用的 agent 技能。
推演图是**分析结论的可视化**：先有基本面/估值/多空结论，才有情景锚点。

- 形态：自包含 HTML（内联 SVG，红涨绿跌蜡烛 + 概率锥 + 催化剂时间轴，零依赖离线可看）
- 依赖：纯 Python 3.10+ 标准库；数据来自 MCP 行情工具（或手工转录的真实行情）
- 灵感：scenario fan chart（机构策略会常用形态）

## 结构

```
SKILL.md                        # 工作流 + 6 条硬性门控
scripts/gen_forecast.py         # 输入 JSON → 推演图 HTML（含自动校验）
scripts/fetch_ohlc.py           # 零依赖行情采数（东财公开API，供无MCP环境）
references/scenario-method.md   # 锚点推导 / 概率赋值 / 锥宽纪律 / 误用清单
references/example-zjinnolight.json  # 完整真实案例（即输入契约模板）
```

## 在 WorkBuddy 中使用

WorkBuddy 用同一套 Agent Skills 规范（SKILL.md + scripts），直接兼容：

1. **导入**：WorkBuddy 客户端 → 左侧「技能」→「上传技能」→ 选择本目录打出的 zip
   （`zip -r kline-scenario-forecast.zip kline-scenario-forecast/`），导入时自动过安全检测
2. **采数**：WorkBuddy 沙盒里没有行情 MCP → 走 `scripts/fetch_ohlc.py`（纯标准库，
   东财公开接口），SKILL.md 的 Step 1 方式 B 即为此场景设计
3. **分析前置**：推演图需要先有分析结论；可在 WorkBuddy 里先让它做基本面/估值/多空
   分析（贴入研报/新闻），再触发本 skill 画图
4. 若 WorkBuddy 已配置行情类 MCP，优先走方式 A；整张图数据必须同源

## 三步跑通

```
1. 采数：MCP get_stock_performance 取 OHLC 前复权（<60根再补一月收盘价给 MA60）
2. 设计：按 references/scenario-method.md 定三情景锚点/概率/催化剂
3. 生成：python3 scripts/gen_forecast.py --input case.json --out report.html --open
```

> ⚠️ 未来路径为情景示意（fan chart），不是价格预测；概率为主观权重，
> 锚点必须可追溯至分析结论。不构成投资建议。
