---
name: pa-agent-cli
display_name: PA Agent K线分析
display_name_en: PA Agent CLI
description: PA Agent CLI分析器 - 两阶段AI驱动K线分析+K线图生成。基于wooluo/PA-agent项目，AKShare数据源，GLM-5.2/DeepSeek推理。
description_zh: PA Agent CLI 分析器：两阶段 AI 驱动 K 线分析 + K 线图生成，基于 wooluo/PA-agent 项目，AKShare 数据源，GLM-5.2/DeepSeek 推理。
description_en: PA Agent CLI analyzer - two-stage AI-driven candlestick analysis plus chart rendering, built on wooluo/PA-agent with AKShare data and GLM-5.2/DeepSeek inference.
version: 1.0.0
---

# PA Agent CLI 分析器

## 概述

基于 wooluo/PA-agent 项目的CLI分析工具，提供两个版本：

### ⚡ 极速版 (`cli_analyze_fast.py`) — 30-60秒
单阶段AI分析：诊断+决策一次API调用完成。适合着急时快速判断。
- 精简prompt（~2K token vs 普通版150K）
- 单次API调用（vs 两阶段两次调用）
- 输出：诊断(周期/方向/形态/支撑阻力) + 决策(类型/三价/信心/胜率)
- 同样支持K线图生成

### 🔍 普通版 (`cli_analyze.py`) — 60-90秒
两阶段完整AI K线分析：
- **阶段一（市场诊断）**：K线形态识别 → 市场周期判断 → 闸门（gate）决策
- **阶段二（交易决策）**：基于诊断结果 + 策略文件 → 出入场/止损止盈建议
- **K线图生成**：暗黑主题K线图，含MA5/10/25/60、EMA20、入场/止盈/止损标线、支撑阻力位

数据源：AKShare（东财/新浪双源降级）
AI引擎：GLM-5.2（智谱）或 DeepSeek
项目路径：`~/projects/PA-agent/`

## 触发条件

- **快速分析XX股票** / **极速分析XX** → 极速版
- **全面分析XX股票** / **PA分析XX** → 普通版

## 使用方法

### 0. 极速分析（推荐日常使用）
```bash
cd ~/projects/PA-agent && python3 tools/cli_analyze_fast.py 600519
cd ~/projects/PA-agent && python3 tools/cli_analyze_fast.py 600519 --chart    # 含K线图
cd ~/projects/PA-agent && python3 tools/cli_analyze_fast.py 600519 --json    # JSON格式
cd ~/projects/PA-agent && python3 tools/cli_analyze_fast.py 600519 -n 60       # 更多K线
```

### 1. 完整分析 + K线图（不着急时）

```bash
cd ~/projects/PA-agent && python3 tools/cli_analyze.py 600519 -n 30 --chart
```

分析完成后自动生成K线图，打印PNG路径。Hermes用`vision_analyze`查看后`MEDIA:`发送给用户。

### 2. 独立生成K线图（无需AI分析）

```bash
cd ~/projects/PA-agent && python3 tools/render_chart.py 600519
cd ~/projects/PA-agent && python3 tools/render_chart.py 600519 -n 100
cd ~/projects/PA-agent && python3 tools/render_chart.py 600519 --entry 1800 --sl 1700 --tp 1950
cd ~/projects/PA-agent && python3 tools/render_chart.py 600519 --support 1720,1680 --resist 1880,1950
```

打印PNG绝对路径。适合快速出图或五层选股后标注买卖位。

### 3. JSON格式输出

```bash
cd ~/projects/PA-agent && python3 tools/cli_analyze.py 600519 -n 30 --json
```

### 4. 指定K线数和周期

```bash
cd ~/projects/PA-agent && python3 tools/cli_analyze.py 600519 -n 50 -tf 1w --chart
```

### 参数说明

**cli_analyze_fast.py（极速版）:**
- `symbol` — 股票代码
- `-n` — K线根数，默认30
- `--chart` — 生成K线图
- `-o` — 指定PNG输出路径（默认 /tmp/{symbol}_fast.png）
- `--json` — 输出原始JSON

**cli_analyze.py（普通版）:**
- `symbol` — 股票代码（000001、600519等）
- `-n` — K线根数，默认30
- `-tf` — 周期：1d/1w/1h/4h，默认1d
- `--chart` — 分析后生成K线图（含决策线+支撑阻力位）
- `-o` — 指定PNG输出路径（默认 /tmp/{symbol}_{timeframe}_{bars}.png）
- `--json` — 输出原始JSON

**render_chart.py:**
- `symbol` — 股票代码
- `-n` — K线根数，默认70
- `-tf` — 周期：1d/1w/1h，默认1d
- `-o` — 输出PNG路径
- `--entry` / `--sl` / `--tp` / `--tp2` — 入场/止损/止盈TP1/TP2价格线
- `--support` / `--resist` — 支撑/阻力位（逗号分隔）

## K线图样式

- 暗黑主题 (#0d1117) matplotlib渲染
- **标题栏**：`{代码} {名称} {周期} — 最近N根K线`（通过东财API自动查询股票名称）
- 蜡烛图：**红涨绿跌**（A股配色）
- 技术指标线：EMA20(黄)、MA5(紫)、MA10(蓝)、MA25(橙)、MA60(绿)
- 决策标线：入场(蓝)、止盈TP1(红)、止盈TP2(浅红)、止损(绿) — 虚线（A股配色）
- 支撑(青) / 阻力(粉) 虚线
- 左上角：订单类型badge + 诊断/交易/胜率置信度
- 做多(红)/做空(绿)方向箭头（A股配色）
- 1136x496 @ 120dpi

## 输出结构

### 阶段一（stage1）关键字段
- `gate_result`: proceed / no_entry / skip
- `cycle_position`: trending_tr / broad_channel / tight_channel / climax / accumulation
- `direction`: bullish / bearish / neutral
- `detected_patterns`: 检测到的K线形态列表
- `key_signals`: 关键信号描述
- `support_levels` / `resistance_levels`: 支撑/阻力位
- `bar_by_bar_summary`: 逐K线分析摘要
- `diagnosis_confidence`: 诊断信心度

### 阶段二（stage2）关键字段
- `decision`: 交易决策（order_type, order_direction, entry_price, stop_loss, take_profit等）
- `terminal`: 终端决策（buy/hold/sell）
- `diagnosis_summary`: 诊断摘要
- `decision_trace`: 决策过程追踪
- `next_cycle_prediction`: 下一周期预测

## 依赖

- PyQt6（PA-agent util/event_bus依赖）
- akshare（K线数据）
- matplotlib（K线图渲染）
- API key（配置在 `~/projects/PA-agent/config/settings.json`）
- 可选环境变量 `PA_AGENT_BAOSTOCK_FALLBACK=1` 启用baostock备用源

## 耗时参考

- **极速版**：~20秒（单次API，~2K prompt token，GLM-5.2 thinking=disabled）
- **普通版**：60-90秒（DeepSeek）/ 3-5分钟（GLM-5.2 thinking模式）
- **独立出图**：5-10秒（仅数据拉取+matplotlib渲染）
- 极速版token消耗约4K vs 普通版约150K（含KV-cache命中）

## 管线事件序列

正常流程：`Stage1Started -> Stage1Done -> Stage2Started -> Stage2Done -> RecordSaved`
异常：`Stage1Failed`（JSON校验失败）或 `Stage2Failed`

## 快速分析流程（"快速分析XX" / "极速分析XX" → 极速版）

用户着急时只跑极速版+K线图，跳过五模型/基本面/资金面：

```bash
cd ~/projects/PA-agent && python3 tools/cli_analyze_fast.py {CODE} --chart
```

发送K线图（`MEDIA:/tmp/{CODE}_fast.png`）+ 文字诊断结果即可。

## 全面分析流程（"全面分析XX股票" → 普通版）

用户触发"全面分析XX股票"时使用**普通版**cli_analyze.py，按以下顺序并行执行：

### Step 1: 并行拉取数据（3个tool call同时发出）
```bash
# PA Agent 两阶段AI分析 + K线图
cd ~/projects/PA-agent && python3 tools/cli_analyze.py {CODE} --chart -n 60

# 五模型量化（GARCH/HMM/Kelly/PCA）
cd ~/oddindicators && python3 scripts/quant_models.py --code {CODE} --name {NAME}
```
注意：`quant_models.py` 用 `--code`/`--name` 标志，不是位置参数。`quant_engine.py` 是纯函数库无CLI入口，不要尝试直接运行。

### Step 2: 基本面 + 资金面
用东财API拉基本面（`push2.eastmoney.com/api/qt/stock/get`，字段值除以100）和资金流向（`push2.eastmoney.com/api/qt/stock/fflow/daykline/get`）。⚠️ 见 `references/data-source-gotchas.md` 的API陷阱。

### Step 3: 综合报告
合并PA诊断 + 五模型 + 基本面 + 资金面，用Telegram纯文本格式发送（不用markdown管道表格）。评级行：🔥≥75 ✅≥60 ⚠️≥45 🔶≥30 🔴<30。

### Step 4: 发送K线图
`send_message` 发送 `MEDIA:/tmp/{CODE}_1d_60.png`

⚠️ **vision_analyze限制**: GLM-5V-Turbo（智谱视觉模型）当前未开放权限(429错误)，无法用`vision_analyze`查看K线图内容。直接发送图片让用户查看即可，不要尝试让AI分析图片。

### 数据源可靠性速查
- **PA Agent (AKShare)**: ✅ 最可靠，新浪→东财→baostock三级降级
- **quant_models**: ✅ 本地K线计算，可靠
- **东财基本面API**: ✅ 可靠（注意除以100）
- **东财资金流向**: ⚠️ 仅返回最近1日数据
- **thsdk**: ⚠️ 可能返回空，接口不稳定
- **东财f277/f278**: ❌ 返回垃圾值，不要用
- **腾讯API**: ✅ 备选，返回GBK编码

详见 `references/data-source-gotchas.md`。

## 已知问题与踩坑

### GLM-5-Turbo不能用于决策输出（2026-06-27确认）
- GLM-5-Turbo做技术分析推理（Stage1诊断）OK
- **Stage2 structured JSON输出失败**：返回纯文本而非JSON，validation_error
- **结论**：极速版/普通版都必须用GLM-5.2或DeepSeek，不要用GLM-5-Turbo

### GLM-5.2 thinking模式控制
- 普通版（cli_analyze.py）：保持thinking模式，走完整两阶段推理
- 极速版（cli_analyze_fast.py）：**必须 `thinking=disabled`**，否则50-65秒且JSON不稳定
- 极速版通过 `extra_body={"thinking": {"type": "disabled"}}` 强制关闭thinking
- 关闭后极速版20秒完成，JSON输出稳定

### K线图MA均线方向BUG（2026-06-27修复）
- **问题**：`_render_chart()` 里 `bars_newest_first` 做了 `reversed()` 转成 oldest→newest 绘图，但 `ma_lines`（MA5/10/25/60）**没有反转**，直接按 newest-first 绘制
- **症状**：最新MA值（如MA5=23.04）画在最左边老K线（收盘~19.6）上方，整条MA线跟价格完全错位
- **修复**：`trade_logger.py` 第293行，MA数据先 `reversed()` 再绘图
- **影响范围**：所有调用 `_render_chart` 的路径（极速版、普通版、独立出图）都受益于此次修复
- **验证方法**：`ind.ma5[0]`（newest MA5）应对应 `bars[0]`（newest bar）的close，反转后绘制在最右侧

## 多节点部署与同步

| 节点 | 路径 | SSH | 同步方式 |
|------|------|-----|---------|
| **台式机(主力)** | `~/projects/PA-agent/` | 本机 | git push/pull |
| T490 | `~/projects/PA-agent/` | `ssh t490` | git pull |
| VPS | `/opt/PA-agent/` | `ssh vps`(root用户) | git clone/pull |

**注意**: VPS是root用户，`ssh vps`对应`~/.ssh/config`里的`Host vps`(User root, Port <PORT>, key=id_ed25519)。VPS没有`~/projects/`，PA-agent在`/opt/PA-agent/`。

**同步流程**: 台式机改代码 → `git add/commit/push` → T490 `git pull` → VPS `git pull`。如有冲突(远程有新commit)，用`git pull --rebase`，冲突用`git checkout --theirs`取远程版再补修复。

## 注意事项

- 仅支持A股（深市/沪市），暂不支持美股
- 日线数据走新浪->东财->baostock三级降级
- AKShare API有0.9s节流间隔，自动处理
- API key通过环境变量或 settings.json 配置
- 阶段一gate_result=skip时，阶段二仍会运行但会标记gate_shortcircuited
- `_render_chart` 接收的数据方向是 newest-first（bars[0]=最新K线），函数内部自动反转绘图
