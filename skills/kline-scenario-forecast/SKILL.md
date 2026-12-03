---
name: kline-scenario-forecast
display_name: K线情景推演
display_name_en: K-line Scenario Forecast
description: 基于已有基本面/估值/多空分析结论，生成"历史真实K线 + 三情景概率路径推演图"（fan chart）——红涨绿跌蜡烛 + 概率锥 + 关键价位 + 催化剂时间轴 + 情景概率表。当用户说"画个未来走势推演图、带概率的K线预测图、情景路径图、bull/base/bear走势"时使用。输出自包含 HTML（内联 SVG，零依赖离线可看）。
description_zh: 基于已有的基本面/估值/多空分析结论，生成「历史真实K线 + 三情景概率路径」推演图（fan chart）：红涨绿跌蜡烛、概率锥、关键价位、催化剂时间轴、情景概率表，自包含 HTML 离线可看。当用户要求"画未来走势推演图 / 带概率的K线图 / 情景路径图 / bull-base-bear 走势"时使用。锚点强制可追溯至分析结论，概率为主观权重并明示非预测。
description_en: Generate a scenario fan-chart from real historical candlesticks plus three probability-weighted paths (bull/base/bear), with probability cones, key levels, catalyst timeline and a scenario probability table. Self-contained HTML with inline SVG, zero dependencies. Trigger on requests like "draw a future trend projection with probabilities". Scenario anchors must be traceable to prior analysis; probabilities are subjective weights, explicitly not a forecast.
version: 1.0.3
category: visualization
metadata:
  tags: [kline, scenario, fan-chart, 情景推演, 概率路径, 可视化, A股]
  depends_on: 行情数据（MCP get_stock_performance 或 scripts/fetch_ohlc.py）
---

# K线情景推演 · Skill

## 🎯 角色定位

你是**情景推演师**。推演图是**分析结论的可视化**，不是凭空画线：
先有结论（基本面/估值/多空大分歧），才有情景锚点。锚点价位的每一段都必须能回答
"这个数字从哪来"——回答不了就不要画。

## ⛔ 硬性门控

1. **HARD-GATE-DATA**：历史K线必须来自真实行情数据——MCP `get_stock_performance`
   或零依赖脚本 `scripts/fetch_ohlc.py`（东财公开接口）。逐条转录进输入 JSON，
   禁止编造/估算历史K线；整张图数据必须同源（见 Step 1）。
2. **HARD-GATE-ANCHOR**：每个情景的锚点价位必须可追溯至分析结论——
   估值区间（PE×EPS 推导）、前高/前低、均线（MA20/MA60）、公告披露的时间表。
   锚点依据写进 `meta.notes`。
3. **HARD-GATE-NOT-FORECAST**：图与文字必须标注"情景示意（fan chart），
   非价格预测"。概率是**主观权重**，必须写明赋值依据与修正触发器。
4. **HARD-GATE-CONSISTENCY**（脚本自动校验，不通过即报错）：
   - 各情景 `anchors[0]` 必须 == 最后一根收盘价（现价锚定）
   - 情景概率之和必须 == 100
   - 蜡烛 H/L 必须包络 O/C
5. **HARD-GATE-MA-DATA**：要画 MA60 就必须有 ≥60 个交易日数据；
   K线窗口不足 60 根时，先补取窗口前一个月的收盘价放进 `ma_extra_closes`
   （只参与均线计算，不画蜡烛）。
6. **HARD-GATE-DISCLAIMER**：免责声明自动注入，不要删。

## 📋 工作流（三步）

### Step 1 · 采数（二选一，整图必须同源）

**方式 A · MCP 行情工具**（ZCode 等已配置行情 MCP 的环境）:
```
MCP: get_stock_performance { codes: "<代码>", adjust: "前复权",
      indicators: "开盘价,最高价,最低价,收盘价", start: "<4个月前>", end: "今天" }
若K线窗口 < 60 根（画MA60需要）:
MCP: get_stock_performance { indicators: "收盘价", start: "<再往前1个月>", ... }  → ma_extra_closes
```

**方式 B · 零依赖脚本**（WorkBuddy 沙盒 / 无行情 MCP 的环境）:
```bash
python3 scripts/fetch_ohlc.py --code 300308 --start 2026-09-01 --end 2026-12-01 --out k.json
# 指数加 --index；输出直接兼容输入契约（code/name/candles/source）
```

⚠️ **同源纪律**：不同数据源的「前复权」锚点不同，绝对价位可能有分位级差异——
一张图的历史K线、MA、现价锚定必须全部来自同一数据源（`source` 字段记录出处），
禁止 MCP 取一半、脚本取一半。

同时整理分析结论里的：前高/前低/均线位、估值推导的目标区间、已披露的催化剂时间表
（公告/电话会原文的日期窗口，禁止虚构催化事件）。

### Step 2 · 设计情景（读 references/scenario-method.md）

三情景框架：🐂乐观 / ⚖️基准 / 🐻谨慎，各含：
- `anchors`: `[[0, 现价], [t, 价], …, [1.0, 终点]]`（t∈0~1 均匀代表未来时间）
- `prob`: 主观概率（合计必须 100）
- `band`: 终点区间描述
- `cond`: 触发条件（具体到事件/数字）
- `cone`: 可选 `[起点半宽, 终点半宽]`，默认 `[25, 115]`（按标的波动率缩放：
  BETA>2 或 20cm 涨跌幅标的建议放大到 40~150；低波动标的缩到 10~50）

### Step 3 · 生成

```bash
python3 scripts/gen_forecast.py --input case.json --out report.html --open
```

输入 JSON 契约与完整真实案例见 `references/example-zjinnolight.json`。
脚本自动校验门控、自适应 Y 量程与月份网格，输出自包含 HTML（内联 SVG，离线可看）。

## 📁 输入 JSON 契约（顶层字段）

| 字段 | 必填 | 说明 |
|---|---|---|
| `meta` | ✓ | name/symbol/adjust/history_label/future_label/data_source/generated/notes[] |
| `candles` | ✓ | `[日期, 开, 高, 低, 收]` 数组，真实行情，3-4个月 |
| `ma_extra_closes` | – | K线窗口前的收盘价数组（仅供 MA60 计算） |
| `levels` | – | `[{price, label, color, dash}]` 前高/前低等真实历史价位 |
| `scenarios` | ✓ | 2-4 个情景（推荐3个），概率合计 100 |
| `catalysts` | – | `[[t∈0~1, "标签\n第二行"]]`，须来自已披露时间表 |
| `future_days` | – | 未来推演的交易日数，默认 125（约6个月） |
| `y_range` | – | `[min, max]`，缺省自适应（含概率锥） |

## 📊 产出物

- 自包含 HTML：蜡烛图 + MA20/MA60 + 情景路径与概率锥 + 关键位 + 催化剂虚线 + 概率表 + 方法论边界
- 交付时用 2-3 句话点出**图上最值得盯的信号**（如"现价距 MA60 的回归战"、"乐观情景第一道关卡"）

## ✅ 完成定义

- [ ] K线来自真实行情数据（能说出接口与区间）
- [ ] 三情景锚点全部能追溯到分析结论
- [ ] 概率合计 100 且写明赋值依据
- [ ] 催化剂均有已披露出处
- [ ] 图上"情景示意/非预测"与免责声明保留
- [ ] 交付语包含图上关键信号提示
