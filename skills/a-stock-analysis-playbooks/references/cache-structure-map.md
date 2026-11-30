# `.cache/<ticker>/` 产物结构速查

> 实测：600498.SH @ 2026-09-18（stage1 全量重采后）。省去每次猜键名的多轮 probe。
> 注意：每维数据包在 `.ticker` + `.data` 双层包装里——直接 `dims["2_kline"]["data"]` 取内容。

## raw_data.json 顶层键

```
ticker / market / fetched_at (ISO 时间·新鲜度第一查)
dimensions (23 维 dict)
fund_managers (list·~589 行基金持仓明细，含 fund_code/fund_url，读整文件会撑爆日志)
similar_stocks
_integrity (coverage)
```

## dimensions 23 维键名

`0_basic, 1_financials, 2_kline, 3_macro, 4_peers, 5_chain, 6_research, 7_industry, 8_materials, 9_futures, 10_valuation, 11_governance, 12_capital_flow, 13_policy, 14_moat, 15_events, 16_lhb, 17_sentiment, 18_trap, 19_contests, 20_valuation_models, 21_research_workflow, 22_deep_methods`

### 高频用到的内部路径

- **K线**：`dims["2_kline"]["data"]` → `kline_count`、`indicators{last_close, ma5, ma10, ma20, ma60, ma120, ma200, above_ma20…}`、`candles_60d[{date, open, close, high, low}]`（末端 bar 即最新交易日）
- **事件**：`dims["15_events"]["data"]` → `event_timeline[]`（"YYYY-MM-DD · 标题"字符串）、`recent_news[{date,title,type,source}]`、`catalyst[]`、`disclosures_count`、`news_count`
- **basic**：`dims["0_basic"]["data"]` → `name/price/change_pct…`；部分源失败会留 `_xq_basic_err/_info_err/_em_direct_err` 等错误键（RemoteDisconnected 常见）——有错误键不代表整维废，看有效字段
- **缺口**：`_data_gaps.json` → `{coverage_pct, critical_missing, tasks[{dim, field, label, severity, suggested_actions, status}]}`

## panel.json 顶层键

```
ticker
panel_consensus        # float 骨架共识分
vote_distribution      # {strongly_buy, buy, watch, wait, avoid, n_a, skip}
signal_distribution    # {bullish, neutral, bearish, skip}
investors[66]          # 每人: investor_id/name/group/avatar/signal/confidence/
                       #       score/verdict/reasoning/comment/headline/pass/fail/
                       #       weight_pass/weight_total/ideal_price/period/
                       #       time_horizon/position_sizing/what_would_change_my_mind
school_scores          # ⚠️ 红线：必须 dict-of-dict（见 SKILL 坑#12）
consensus_formula
```

role-play 回写以 `investor_id` 对位；skip 成员（如美股票的游资 23 人）不要翻盘。

## stage1 返回/评分特征（部分，含常见"0 值=缺口"陷阱）

`sentiment_heat / sentiment_label / trap_signals_hit / trap_level / is_safe / xq_cube_count / fund_manager_count / fund_manager_max_5y_return / has_top_fund_holder / macro_rate_cycle / macro_rate_easing / shares_outstanding_yi / eps / bvps / fcf_latest_yi / ebitda_yi / total_debt_yi / cash_yi / gross_margin / ps / industry_growth / market_share / peg / gross_margin_expanding / ai_chain_hit / ai_chain_tier / ai_evidence_grade / ai_penalties / ai_chokepoint_score`

- `bvps/total_debt_yi/cash_yi = 0`、`industry_growth = 0`、`peg = 99` 多为**数据缺口**而非真实值——引用前对照 `_data_gaps.json`，别当真数进叙事。
- 交叉校验锚：`shares_outstanding_yi × price ≈ 总市值`（实测 13.582 亿股 × 43.99 = 597.5 亿 ✓）。

## 运维注记

- stage1 的 stdout 结果 dict 极大（实测 195KB，含基金持仓全量）——验收别读全日志，直接按上文路径抽查缓存 JSON。
- `mv .cache/<T> .cache/<T>_MMDDbak` 归档后旧 panel 骨架可作对照（共识漂移=叙事素材）。
