# 实盘 vs 模拟盘：交易归属查证（"是不是你卖的"类问题）

场景：用户问"X股票是你这边卖出的么 / 谁卖的"。2026-08-24 药康生物(688046)案例实战验证。

## 三层交易体系（必须先分清）

| 层 | 是什么 | 数据位置 | AI 能否下单 |
|----|--------|----------|------------|
| 1. 真实券商账户 | 首创证券实盘 | `~/oddindicators/data/portfolio.json`（含 broker/closed_positions 字段）、`data/position.json` | **不能**，只读快照，无任何下单通道 |
| 2. Hermes AI 模拟盘 | V9.1冠军策略引擎 v2.0，100万虚拟资金 | 引擎 `scripts/simulation_engine.py`，状态 `public/data/simulation.json`，看板 https://o.secscan.vip/simulation | 会自动买卖（虚拟资金） |
| 3. 外部妙想模拟盘 | mx-moni skill 对接的东财妙想平台 | API mkapi2.dfcfs.com | 走 mx-moni API |

## 查证流程（按序）

1. **查实盘**：读 `portfolio.json` + `position.json` 的 positions/closed_positions。不在其中 → 与真实账户无关。
2. **查自建模拟盘**：
   - 本地 `public/data/simulation.json`（**注意：可能是旧的**，见下）
   - 看板 o.secscan.vip/simulation —— JS 渲染，`browser_navigate` 返回空快照属正常，**必须再调 `browser_snapshot`** 才能看到持仓/信号/交易记录
3. **信号来源交叉**：grep 该股票代码于 `data/`（扫描报告/龙虎榜出现 ≠ 买卖过）
4. **答复模板**：明确区分"实盘从未持有/卖出"与"模拟盘按规则卖出"，给出触发规则原文（如"止盈:峰值+32.7%→回落2.3%≥0.5%"）。

## V9.1 模拟引擎规则（源码头注释，scripts/simulation_engine.py）

- 触发：工作日 **10:30 / 14:45**（UTC+8）
- 止损 -8%；止盈激活 +3%，**从峰值回落 ≥0.5% 卖出**；最长持仓 10 天；最多 2 只；单只 ≤50%
- 选股输入：`data/buy_candidates.json`（V9.1扫描）+ `data/signals/v3_latest.json`（V3信号）
- 大盘过滤：上证 < MA5 且 < MA10 → 空仓不买

## 架构事实（2026-08-24 确认）

- **引擎跑在 VPS，不在本机**：本地 simulation.json 停在 08-04、crontab 无调度 → 实际调度在 VPS <VPS-IP>（scp 端口 <PORT>）
- 本机 crontab 每 10 分钟把 `data/portfolio.json` scp 上 VPS；21:00 有 sync_from_vps.sh / sync_vps_hermes.sh
- 看板"🤖 V9.1冠军策略"页 = 该引擎的模拟盘视图（交易笔数/信号/资产曲线）

## 坑点

- 本地 simulation.json 过期 ≠ 引擎死了，先查远端看板再下结论
- 网络验证命令（dig/curl VPS）可能被安全扫描拦截——被拦即停，用已有本地证据回答，不要换姿势重试
- 龙虎榜席位数据（如章盟主买入）出现在报告里 ≠ 本系统操作过，引用时注明是外部数据
