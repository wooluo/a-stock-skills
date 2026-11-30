# wangwang-etf.com API 契约（v1 · 2026-11 实测）

所有接口为 HTTPS GET，返回 JSON，无鉴权。Base: `https://wangwang-etf.com`。
路径均为相对路径。数据约在每日收盘后更新（`data_refreshed_at` 可见更新时间戳）。

## 1. `data/universe.json`

49 只 ETF 全景清单（数组），核心字段：

| 字段 | 说明 |
|---|---|
| `code` / `name` / `exchange` | 6位代码 / 简称 / SH-SZ |
| `display_group` | 展示分组（宽基/沪深300、周期/资源、观察/非汇金证金主持仓…） |
| `latest_report_date` | 最新披露报告期 |
| `latest_combined_ratio_pct` | 汇金+证金合并持有比例（%） |
| `latest_combined_value_yi` | 合并持有市值（亿元） |
| `rank_by_combined_ratio` | 按占比排名 |
| `manager` | 基金管理人 |
| `dashboard_eligible` | 是否进入站内仪表盘 |

**分组**：宽基（沪深300×4、上证50、上证180、中证500×3、中证800、中证1000×4、创业板×3、科创50×3、深证100、MSCI中国A50）、周期/资源、成长/制造/科技、消费/医药、金融/稳定权重、跨境/海外、货币/现金ETF、观察/非汇金证金主持仓。

## 2. `data/etfs/{code}.json`

```
meta: 快照（最新前复权价/成交额/份额/披露摘要）
series: 日频数组
  date                    交易日
  etf_qfq_close           前复权收盘价
  etf_qfq_turnover_est_yi 前复权成交额估算（亿元）
  qfq_total_units_yi      前复权份额合计（亿份）
  qfq_delta_units_yi      前复权份额日变动（亿份）——核心字段，早期为 null
  benchmark_close         基准指数点位
disclosures: 定期报告披露数组
  report_date             报告期（季度）
  combined_ratio_pct      汇金+证金合并持有比例
  combined_value_yi       合并持有市值（亿元）
  total_shares_yi_qfq     前复权总份额（亿份）
```

## 3. `data/trends/{indexKey}_recent_week.json`

最近一周趋势表。`meta` 内含全部口径说明（分位基准 2024-01-01 起、
净申赎金额=份额变动×均价估算、分母为指数成交额等）。`rows` 含
ETF 行与合计行（`row_type: "etf" | "aggregate"`）。

## 4. `data/index-turnover/{indexKey}.json`

指数日频点位+成交额：`{date, index_key, index_code, index_name, close, turnover_yi}`。

## 5. `data/margin/{indexKey}.json`（组口径）与 `data/margin/etfs/{code}.json`

融资融券（沪深交易所披露）：`{date, financing_balance_yi, securities_lending_balance_yi,
margin_balance_yi, financing_buy_yi, financing_repayment_yi, financing_net_buy_yi, close}`。

## 6. IF 衍生品面板（沪深300专属）

| 端点 | 内容 |
|---|---|
| `data/futures/hs300-if.json` | 全IF合约合计日频：`turnover_yi`（成交额亿）、`volume_wan`（成交量万手）、`open_interest_wan`（持仓量万手）。中金所月度历史汇总 |
| `data/futures/hs300-if-basis.json` | 近月基差日频：`contract`、`expiry`、`dte`（剩余天数）、`basis_rate_pct`（基差率%）、`same_dte_percentile`（同DTE 8年历史分位）、`history_sample_count` |
| `data/futures/hs300-if-member-positions.json` | 前20会员日频：`top20_long_wan`、`top20_short_wan`。⚠️ 多空两榜成员不同，非全市场持仓 |

## 7. indexKey 映射（trendGroupMap）

| display_group | indexKey |
|---|---|
| 宽基/沪深300 | hs300 |
| 宽基/上证50 | sse50 |
| 宽基/上证180 | sse180 |
| 宽基/中证500 | csi500 |
| 宽基/中证800 | csi800 |
| 宽基/中证1000 | csi1000 |
| 宽基/创业板 | chinext |
| 宽基/科创50 | star50 |
| 宽基/深证100 | sz100 |

其余组（行业/跨境/货币/观察）无趋势数据。

## 缓存与限频

- `wwfetch.py` 本地缓存 TTL：universe/groups 6h，其余 2h；`--no-cache` 强制刷新。
- 站点为个人维护，请求请克制（bundle 命令已合并请求；不要循环高频轮询）。
