# panel.json 角色回写与共识重算（agent 介入阶段实操）

适用：Stage1 出 panel.json 后，agent 按最新盘面回写评委判断时的**聚合字段维护、validator 真校验、跨节点协作**。2026-09-16 烽火通信(600498.SH)实战沉淀（当日 +4.99% 放量突破，回写 D/F/G 三组 9 席位，共识 17.55→20.76）。

## 结构红线（违反即崩）

1. **`school_scores` 必须保持 dict-of-dict**：每个值是完整统计 dict（group/label/desc/n_members/n_active/consensus/avg_score/score_mean/vote_consensus/verdict/bullish/neutral/bearish/skip/dominant_signal）。
   重算时写成 `{"A": 26.2}` 纯 float → stage2 崩在 `lib/pipeline/score_fns.py`（`s.get("verdict")` on float）。
   - 误伤后可从 `.cache/{ticker}/synthesis.json` 的 `school_scores` 抢救原结构（Stage1 用回写前 panel 生成）。
2. 回写 investors 后必须**同步重算**顶层 `panel_consensus` + `consensus_formula`，否则 agent_analysis.panel_insights 引用的共识数与报告不一致。
3. `buy_zones` 四派（value/growth/technical/youzi）每个都要 `price`（数值）+ `rationale`（≥5 字）。

## 共识重算公式（v2.15.5 口径）

```
score_mean     = 活跃评委（signal≠skip）均分
vote_weighted  = (bullish×1.0 + neutral×0.6) / active × 100
consensus_raw  = 0.65×score_mean + 0.35×vote_weighted
polarize      ≈ raw × sqrt(raw/50)        # 实测 4 点误差 <0.5
consensus_final = panel_consensus
```

- 组内 verdict 阈值：≥75 重仓 / ≥65 买入 / ≥50 关注 / ≥35 谨慎 / 否则回避
- agent 重算后在 `consensus_formula` 加 `role_play_adjusted: "日期 + 回写了哪些席位 + polarize 重算说明"`

## validator 调用陷阱（重要）

`lib/agent_analysis_validator.py` 的 `__main__` **只跑内置自测 fixture**——argv 传文件路径不会校验该文件，打印出的 warning/error 全是 fixture 的（曾误导去"修"根本不存在的 4 条 warning，白耗一轮）。真校验必须 import：

```python
import sys, json; sys.path.insert(0, 'lib')
from agent_analysis_validator import validate, format_issues
print(format_issues(validate(json.load(open('.cache/{ticker}/agent_analysis.json')))) or '✅ 0 issues')
```

## 跨节点协作（T490 ↔ 台式机等分析节点）

- 跨机传输一律 **tar 管道**（scp 循环会被安全层拦，被拦永不重试）：
  - 推：`tar czf - agent_analysis.json panel.json | ssh <node> 'mkdir -p <scripts>/.cache/<TICKER> && tar xzf - -C <scripts>/.cache/<TICKER>/'`
  - 拉：`ssh <node> 'cd <scripts>/reports/<TICKER>_<date>/ && tar czf - full-report-standalone.html share-card.png war-report.png' | tar xzf -`
- 节点上 stage2 单跑：`python3 -c "from run_real_test import stage2; stage2('600498.SH')"`
- 台式机节点已知限制：push2his.eastmoney IPv6-only 拒 IPv4 → K线走腾讯/新浪兜底；缺包 pip --user 直装（akshare 等）。
- **验收 agent 内容真进正文**：grep 报告 HTML 中 role-play 关键词（评委名+新分数/当日新论据），命中才说明合并成功（对应 SKILL.md 坑位 #7）。

## 当日盘面 vs 旧缓存口径冲突 → role-play 回写弥合

日 K 线 API 当日 bar 晚间才落库 → 规则引擎/panel 骨架看到的是昨日收盘盘面。当日发生突破/涨停/暴跌时：**不 hack 规则引擎、不改 raw_data**（与坑位 #9 的行情补丁模式区分开——那是改数据，这是改判断）：

1. 找出判据被当日行情直接推翻的评委（如"无题材催化"遇放量首板、"箱体顶 41.44"被击穿）
2. 把逐条推翻写进其 reasoning（标注 `role-play更新(日期)`），headline 给新触发位/确认位/防守位（如"42.71 三日站稳+回踩缩量，破 40.02 作废"）
3. signal/score 相应调整，重算聚合（见上节公式）
4. panel_insights 明说"共识从 X 到 Y 的上移完全来自这一天，若确认位失败则回写作废"——把回写的可证伪性写进报告

实例：600498 09-16 放量 2 倍击穿 3 周箱体顶 → 利弗莫尔 27→45、米内尔维尼 50→58、达瓦斯 37→52（D组 22.7→40.4 谨慎）、股海贼王 9→45（"无题材催化"论据被空芯光纤+定增股东会+放量首板三判据推翻，F组 24→55.3 关注）。
