# 国家队 ETF 数据源 wangwang-etf.com（桃子冰粉）实战档案

> 2026-08-23 接入验证通过：双源价格 0 误差、历史护盘日 4/4 命中。
> 接入代码：`~/oddindicators/scripts/national_team_monitor.py`（本 skill 的第三重确认因子）。

## 站点结构（静态站，无鉴权）

- 首页 wangwang-etf.com（Cloudflare 后；浏览器直访可能被指纹拦截，urllib/curl 带普通 UA 直连可用，不需要 Clash）
- `data/universe.json` — 全部 45 只追踪 ETF 清单（display_group 分组：沪深300×4、中证1000×4、中证500×3、创业板×3、科创50、行业、跨境；汇金+证金合计持仓 1.9 万亿+）
- `data/groups.json` — 分组定义
- `data/etfs/<code>.json` — 单只 ETF 明细：
  - `series[]` 日线（2023-12-29 起 ~640 条）：`date` / `etf_qfq_close` / `etf_qfq_turnover_est_yi` / `etf_qfq_avg_price_est` / **`qfq_delta_units_yi`（当日份额净增，亿份——核心信号字段）**
  - 官方披露期（汇金/证金持仓比例，止于年报期）
  - `refreshed_at`：交易日 ~23:30 更新（cron 值守排 23:50 之后）
- 45 只中 5 只缺日线 series（站方 data_notes 有标注）→ 拉取后必须判 `series` 非空再入篮子

## 口径与陷阱

1. `qfq_delta_units_yi` = 该 ETF **全体持有人**净申赎，非汇金专属。核心宽基（国家队占持仓 70%+）恐慌日暴增可归因国家队；日常小额净申赎是噪音（监控脚本用 0.5 亿份噪音线 + 滚动 P90 过滤）。
2. 官方持仓明细止于年报期 → 只能做低频校准，日频信号只能靠份额变化推断。
3. 价格是腾讯 qfq 前复权口径，与腾讯 fqkline 完全一致（510310 双源比对 2026-08-21 收盘 4.550 分毫不差）——新 ETF 入篮前先做一次双源价格抽查。

## 检测器验证基准（改阈值/改篮子后必须重跑，全命中才算改对）

| 日期 | 事件 | 篮子净流入 | 分位 |
|---|---|---|---|
| 2024-01-22 | 雪球敲入危机 | 341.2亿 | P100 |
| 2024-02-07 | 汇金公告扩围 | 435.5亿 | P100 |
| 2025-04-07 | 对等关税恐慌 D1 | 505.5亿 | P100 |
| 2025-04-08 | 对等关税恐慌 D2 | 961.6亿 | P100 |
| 2026-08-19 | 上线首日实盘捕获（恐慌 -4.54%） | 207.3亿 | P98 |

验证命令：`python3 ~/oddindicators/scripts/national_team_monitor.py --verify`（前 4 条必须命中；08-19 为实盘加分项）。

## 接入点速查

- `panic_scan_today.py`：`national_team_context()` → 近 3 日有 STRONG 全体候选 +8 分；当日 PANIC_ONLY -5 分
- cron job `65e26c1a1d9f`：每交易日 23:50，no_agent 静默值守（`~/.hermes/scripts/national_team_alert.py`），有 STRONG/ACCUMULATE 才推送
- 导入用法：`from national_team_monitor import get_signal; get_signal(3)`
