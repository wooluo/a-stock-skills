---
name: etf-fundflow-monitor
display_name: 国家队ETF份额监控
display_name_en: National-Team ETF Monitor
description: 国家队ETF份额监控与信号回测。Use when 问国家队进场、拉wangwang-etf.com数据。
description_zh: 国家队ETF份额监控与信号回测。当用户问国家队进场、要求拉取 wangwang-etf.com 数据时使用。
description_en: National-team ETF share monitoring and signal backtesting - pulls data from wangwang-etf.com when asked about national-team entries.
version: 1.2.0
metadata:
  hermes:
    tags: [etf, fund-flow, national-team, backtest, wangwang-etf]
    related_skills: [strategy-backtest-framework, stock-screening]
---

# ETF 份额/资金流监控（wangwang-etf.com）

## When to Use

- 用户问"国家队/汇金是不是在进"、"能不能跟着国家队做"、"wangwang-etf.com 上的数据"
- 要把 ETF 份额数据拉下来当样本、扩量监控覆盖面、跑国家队信号回测

## 数据源（静态 JSON 直连，无鉴权，无需代理）

`https://wangwang-etf.com` 端点全集（由首页 → `static/app.js` → grep `data/` 端点寻址得到；站点改版时用同法重摸）：
- `data/universe.json` — 全量 ETF 清单（~49 只，display_group 分组）。**批量拉数前必先拉它枚举代码，勿手写代码表**（监控脚本内的 10 只清单只是子集）
- `data/etfs/{code}.json` — 单只全历史日线（2023-12-29 起 ~679 交易日）：qfq 收盘、估算成交额、估算净申赎份额
- `data/groups.json` / `data/if.json` / `data/_recent_week.json` / `data/response.json` / `data/data_notes.md` — 分组、持仓披露、口径说明

## 标准全量拉数流程
1. `curl -sm15 https://wangwang-etf.com/data/universe.json -o ~/oddindicators/data/national_team/universe.json`，枚举代码
2. 写循环脚本拉 `data/etfs/{code}.json` 逐只落盘到 `~/oddindicators/data/national_team/{code}.json`；脚本写到 `~/.hermes/cache/scratch/*.sh` 再单条 `bash` 运行（复合命令触发微信确认门）；已有文件跳过（增量）
3. **覆盖校验**：try json.loads 统计可解析数 vs universe 总数——不存在的 code 源站返回 HTML 错误页会被存成假 .json。缺口先对照 `data_notes.md`：联接基金/货币 ETF 无场内份额数据属源站正常缺数（约 10/49），删掉假文件勿重拉
4. 快照样本与监控缓存分离：`national_team_monitor.py`（`--refresh` 强拉）默认只留近 15 天缓存，勿把它当全量库

## 信号与回测口径（已验证）
- 🔴 STRONG = 篮子当日跌 ≤-1.5% 且净流入 60 日分位 ≥0.9；🟡 静默吸筹 = 篮子涨但 100-200 亿/日级净申购
- 基准回测（10 只等权，2024-01~2026-10）：12 信号，1/3/5/20 日 +0.4/+1.1/+1.1/+3.1%，胜率 75/67/67/75%；信号扎堆期实为同一段行情反复下注（12 次约 9 个独立 episode）
- 给用户的操作结论口径：跟信号时机不跟仓（国家队托底可套三年）；🔴次日买同款宽基，+3~5% 止盈或 5 日不涨走；🟡不追；勿执行成给套牢个股补仓
- 回测脚本模板：`~/.hermes/cache/scratch/nt_backtest.py`（45 行，篮子跌+分位过滤→次日买入→多持有期统计）；窗口加权成本脚本同目录 `nt_windows.py`
- 窗口加权成本 = Σ(净流入份额×估算均价)/Σ净流入份额；均价缺失用当日 qfq 收盘兜底时**先赋兜底变量再乘**——`units * est or close` 绑定成 `(units*est) or close`，est 为 None 时直接 TypeError 崩脚本而不是落到兜底价
- 同一名义窗口按 39 只全量 universe 求和 ≠ 站点表口径（仅宽基），差 5~25% 属口径差异非数据错——交付窗口级金额/成本必须声明求和口径，并与站点表先核对量级再交付

## 叙事核验（用户带来资金结构/市场阶段推演时）

先取本地缓存核实叙事所处的"当下阶段"，再讨论其预测情景——叙事里的现状常与数据相反（如预判"指数涨+份额赎回"背离，实测却是指数大跌+份额加速申购）。回答结构：逐条对数据判定（✅吻合/⚠️偏差）→ 指出实测组合与叙事组合的冲突 → 修正用户的跟踪清单（补其框架缺失的象限）。

- 指数趋势：ifzq qfq 日K `https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=<code>,day,,,130,qfq`，核对高低点与均线位置
- ETF 份额：`~/oddindicators/data/national_team/{code}.json` 估算净申赎序列求累计；科创50 用 588000+588080 两只（权重过半，方向可信，不必逐只核完全部科创 ETF）
- 单日巨额申赎含估算误差（拆分/误记），趋势判断用 3-5 日滑动和，勿拿单日极值做精确解读

## 坑
- 日线份额是**全体净申赎**，非汇金专属流水——无法排除险资/跟随盘；回答用户前先声明此口径局限
- 判定"国家队在进"的特征三件套：量级（百亿/日）+ 篮子同步性（多只宽基同日齐进）+ 逆势方向（跌日进）
- cron 值守每交易日 23:50，仅 STRONG 才推；涨跌数据用篮子等权而非单只
- **信号密度异常自检**：交付前看近 20 交易日 STRONG 次数；≥3 次即超出回测校准密度（全样本才 12 信号）→ 必须在答复中声明"信号密度异常，降级为观察"，勿把高频触发当成加仓理由——恐慌持续期分位窗口被纪录值推高，后续恐慌日自动满分触发是机制性假信号
