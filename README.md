# a-stock-skills

Hermes / OpenClaw agent 的 A 股与美股分析 skill 集 —— 选股、回测、深度个股分析、交易纪律、崩盘监控。

> 本仓库只含 skill 文档与脚本（Markdown + Python），**不含**任何 API key、账号凭据、真实行情缓存、个股分析报告。所有密钥通过环境变量读取。

## 一键安装

```bash
git clone https://github.com/wooluo/a-stock-skills.git
# 把需要的 skill 目录拷到你的 agent 的 skills/ 目录下（Hermes: ~/.hermes/skills/）
cp -r a-stock-skills/skills/* ~/.hermes/skills/
```

每个 skill 目录自带 `SKILL.md`（agent 自动读取）+ 可选 `scripts/`、`references/`、`assets/`。

## Skill 清单（24 个）

### 选股 / 筛股

| Skill | 用途 |
|---|---|
| `stock-screening` | 盘前选股全流程：V9.1 扫描器（MA10 单线 + 资金面因子 + 评分 75–99）→ 盘感资金筛选 → 五模型量化增强 |
| `five-layer-stock-picking` | 五层交叉验证买入决策：量价关系→资金面流向→散户数量变化→筹码峰分布→多周期 K 线趋势 |
| `haotian-stock-picking` | "昊天意志"（政策导向）A 股板块轮动选股框架 |
| `top-trader-strategy` | 顶级游资交易策略 v2：买入看大盘环境，卖出只看个股表现 |
| `bnf-stock-picking` / `bnf-panic-bottom` | BNF（小手川隆）恐慌抄底：5 日跌幅>15% + 恐慌量比>2.0x + 缩量企稳 + 反弹确认 |
| `cb-screening` | 可转债筛选：正股先行，转债跟随 |
| `etf-fundflow-monitor` | 国家队 ETF 份额监控与信号回测 |
| `national-team-etf-flow` | 国家队 ETF 资金动态深度报告：wangwang-etf.com 十接口数据 → 8 维骨架分（份额申赎 / 汇金披露 / IF 基差 / 融资余额）→ UZI 式两段式闭环（评委团 role-play + 多空大分歧辩论 + 情景推演），产出 Markdown + 自包含 HTML 图表仪表盘（指数×份额融合图 / 净申赎柱状图 / IF基差与融资余额走势 / 维度雷达，纯内联 SVG 零依赖） |
| `a-stock-analysis-playbooks` | A 股分析三通道手册集：盘中异动归因 + 财报法证拆解 |
| `pa-agent-cli` | 两阶段 AI 驱动 K 线分析 + K 线图生成（基于 [wooluo/PA-agent](https://github.com/wooluo/PA-agent)） |
| `aidc-stock-trading` | AIDC 全产业链量化交易策略 |

### 回测 / 策略框架

| Skill | 用途 |
|---|---|
| `strategy-backtest-framework` | 本地 K 线缓存驱动的 A 股策略回测框架 |
| `a-stock-quant-strategies` | A 股量化交易策略全流程：筹码集中度、产业链量化、持仓卖出纪律 |
| `unified-trading-strategy-v3` | 统一交易策略 v3（选股 + 调度） |
| `quant-volatility-trading` | 量化波动率交易 |

### 深度个股分析（上游：UZI-Skill）

| Skill | 用途 |
|---|---|
| `deep-analysis` | 个股深度分析：22 维数据采集 → 66 位投资大佬评委 role-play → DCF / 杀猪盘检测 → HTML 报告 |
| `investor-panel` | 65 位投资大佬评审团 |
| `lhb-analyzer` | 龙虎榜深度分析：识别游资席位、机构 vs 游资博弈 |
| `kline-scenario-forecast` | K线情景推演图：历史真实K线 + 三情景概率路径 fan chart（概率锥/关键价位/催化剂时间轴/情景概率表），锚点强制可追溯至分析结论，自包含 SVG 零依赖 |

以上三个源自开源项目 [wbh604/UZI-Skill](https://github.com/wbh604/UZI-Skill)（v3.x），本仓库收录的版本包含本人在其基础上的本地适配，感谢原作者。

### 交易纪律 / 风控

| Skill | 用途 |
|---|---|
| `daily-trading-discipline` | 每日交易纪律冷酷自检 |
| `global-risk-triage` | 跨市场危机判定：美股泡沫 / 海外杠杆雷 |
| `mag7-crash-monitor` | Magnificent 7 美股崩盘监控 |
| `stock-analysis-report` | 个股分析报告模板与本地 K 线缓存分析 |

---

## 前置依赖

- Python ≥ 3.10（`deep-analysis` 建议 3.11+）
- 各 skill 的 `requirements` 见各自 `scripts/requirements.txt`（如 `deep-analysis/scripts/`）
- 数据源：akshare / 东财 / 雪球 / 腾讯行情（免费公开接口，无需 key）

### 可选环境变量（提升稳定性）

| 变量 | 用途 | 哪些 skill 用 |
|---|---|---|---|
| `MX_APIKEY` | 东财"妙想"官方 API（境外/受限网络最稳） | `deep-analysis` |
| `THS_USERNAME` / `THS_PASSWORD` / `THS_MAC` | 同花顺 SDK 登录 | `stock-screening`、`a-stock-quant-strategies` |
| `OPENAI_API_KEY` 等 | LLM 评委 role-play（可选） | `deep-analysis`、`pa-agent-cli` |

不设置也能跑核心流程；缺 key 只影响对应增强功能。

## 数据与合规

- 所有数据来自公开接口，仅供研究，**不构成投资建议**。
- 策略历史回测收益不代表未来表现。`stock-screening` 等策略参数系个人实盘经验调优，请自行验证后使用。
- 仓库不含任何真实账号、密钥、持仓、交易记录。

## License

MIT（见 [LICENSE](LICENSE)）。`deep-analysis` / `investor-panel` / `lhb-analyzer` 部分源自 UZI-Skill，遵循其原许可证。
