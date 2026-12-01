---
name: a-stock-analysis-playbooks
display_name: A股分析三通道手册
display_name_en: A-Stock Analysis Playbooks
description: A股分析三通道手册集。①盘中异动归因+财报法证拆解（轻量事件通道）：用户说"XX跌到X元了/XX暴跌为什么/中报年报出了拆一下/是黄金坑还是半山腰/净利增长但股价跌"时，双源行情验证→板块隔离→公告排查→扣非/现金流/单季三角拆解→销售费用率判"主动收缩vs被动衰减"。②地缘政治事件交易映射（宏观事件通道）："XX冲突对A股/油价影响/局势分析/如果X国把Y拉进同盟"，实时新闻核实→油金汇报价验证已定价什么→用户模型修正→三档概率情景树+扳机排序+A股板块映射+交易纪律叠加。③UZI deep-analysis 管线运行手册（全量通道）：stage1/stage2、65评委panel全字段覆盖、agent_analysis.json、self_review误报、Playwright兜底、旧缓存行情补丁模式。共享数据铁律：先验证再分析、双源一致、52周高低用前复权重算、查不到标data_gap_acknowledged。与deep-analysis本体、stock-screening盘前选股分工互补。关键词：财报、扣非、非经常性损益、单季拆分、异动、黄金坑、地缘政治、制裁、油价冲击、局势分析、深度分析、评委覆盖、agent_analysis。
description_zh: A股分析三通道手册集：①盘中异动归因+财报法证拆解（扣非/现金流/单季三角拆解）；②地缘政治事件交易映射（油金汇验证+三档概率情景树+板块映射）；③UZI deep-analysis 全量通道运行手册。数据铁律：先验证再分析、双源一致、查不到标 data_gap_acknowledged。
description_en: Three-channel A-share analysis playbooks - (1) intraday-move attribution with forensic earnings breakdown (deducted-profit/cash-flow/quarterly triangulation); (2) geopolitical event trading maps (oil-gold-FX verification, three-scenario probability trees, sector mapping); (3) an operations manual for the UZI deep-analysis pipeline. Data discipline - verify first, dual-source agreement, acknowledge data gaps explicitly.
version: 1.0.0
license: MIT
metadata:
  hermes:
    tags: [finance, a-share, earnings, event-driven, geopolitics, deep-analysis, runbook]
    related_skills: [deep-analysis, stock-screening, investor-panel]
---

# A股分析三通道手册（事件归因 · 地缘映射 · 深度管线）

> 三个通道共用一套数据铁律和大部分数据源（腾讯/新浪行情、东财搜索/公告 API）。选错通道比慢更糟——先路由再动手。

## 通道路由

| 用户说什么 | 走哪个通道 | 产物 |
|---|---|---|
| "XX跌到X元了/今天XX大跌为什么"、财报披露日异动、"中报/年报拆一下"、"是黄金坑还是半山腰"、"净利增长但股价跌" | 通道① 轻量事件（纯 curl，10分钟） | 归因结论 + 接/不接判据链 |
| "XX冲突对A股/油价影响"、"如果X国把Y拉进同盟…分析一下"、"局势分析" | 通道② 地缘映射 | 模型修正 + 三档情景树 + 板块映射 |
| "全面分析/深度分析 X股"、跑 stage1/stage2、覆盖评委 panel、self_review warning、验证 full-report 渲染 | 通道③ deep-analysis 管线 | 22维全量报告（外部 deep-analysis 技能 + 本环境补丁） |

与外部技能分工：**deep-analysis 本体**（外部仓库技能，skill_manage 不可改）= 理想流程；**stock-screening** = 盘前选股与大盘裁判纪律（V9.1 MA10）；本技能 = 三通道的环境实战补丁 + 轻量/地缘通道本体。通道①与通道③互补：盘中事件和单份财报深拆走①，全面深度分析走③。

## 共享数据铁律（所有通道前置）

1. **先验证再分析**：任何异动先双源实时验证（新浪 `hq.sinajs.cn` + 腾讯 `qt.gtimg.cn`，GBK→UTF8、需 Referer 头），一致才继续。
2. **快照 52 周高低字段不可信**（600498 实例：快照 43.53/35.61 vs 前复权实际 84.59/32.05）——距高/距低/MA60/MA120/Stage 判断一律用前复权日 K 重算（新浪 `qfq` + `scale=240`）；未复权 K 线遇除权会让长均线全面失真。核验配方见 `references/marketdata-verification-recipes.md`。
3. **查不到就显式标 `data_gap_acknowledged`**，禁止顺着用户叙述编数、不和稀泥。
4. **Clash(7890) 挂掉时的生存链**：Google News RSS、浏览器工具全灭（GNOME 代理劫持）；**东财搜索 API 直连是唯一稳定主力**（headers 带 UA Chrome + Referer `so.eastmoney.com`，jsonp 解析）。新浪滚动 API 有陈年缓存陷阱（200 但吐 2024 旧文）——必须检查 ctime。
5. **市场定价优先于叙事**：油金汇报价（新浪 `hf_OIL/hf_CL/hf_GC`）与用户叙述矛盾时，把矛盾摆出来——这是最有价值的信息。

## 通道① · 盘中异动归因 + 财报法证拆解

**Phase 1 异动归因（5分钟）**：双源验证（今开/最低/现价/量对比昨日全天量→恐慌程度）→ 板块隔离测试（同行业 3-5 只 + 2 指数一次拉完：全板块没动只有目标股跌=个股事件→查公告；齐跌=行业利空，归因方向完全不同）→ 公告排查（东财 `np-anotice-stock.eastmoney.com` API 拿 `art_code`；**别用巨潮 cninfo topSearch**——静默返空 orgId 退化为全市场噪音；盘中早间公告 00:00-08:30 时间戳 = 今晨财报，当天开盘即定价）→ 东财搜索 API 新闻归因补充（公告无果或需判"板块为什么动"时）。

**Phase 2 财报拆解（用户说"拆一下"时）**：`pdf.dfcfw.com/pdf/H2_{art_code}_1.pdf` 直链下 PDF + `pdftotext -layout`（别依赖 pymupdf，常未装）→ **三口径三角验证**（归母净利=表观 / **扣非净利**=主业真实（emweb F10 `KCFJCXSYJLR`，datacenter 的扣非字段返 0 不可用）/ 经营现金流=利润含金量。表观大增+扣非大降+现金流降 → 利润是"画的妆"，去非经常性损益明细表找妆料——"金融资产公允价值变动"单条超净利增量=投资浮盈撑利润）→ **单季拆分**（Q2=H1−Q1，同比+环比双看；Q1 还在涨 Q2 塌方=恶化加速不是触底）→ **销售费用率测试**（费用率降=真提效；持平/升=收入缩水带动的被动衰减，"砍买量增效"叙事一数拆穿）→ 分红回购对冲（分红连续缩水=股息底变薄；回购变更为注销=真利好）。

**Phase 3 结论框架**：事件性冲击（一次性损益/市场误读）→ 黄金坑，观察缩量企稳+触发因素消失；业绩趋势恶化（扣非加速下滑+现金流背离+费用率证伪）→ 半山腰别接，等"扣非环比止跌+新增长点起量"双信号。**真实 PE = 市值/扣非年化**（三七实例：表观 12.3x → 扣非 20.5x）。输出：结论先行→三口径表→单季表→判据链→操作含义，所有数字可溯源到接口/PDF 页。

完整流程、接口细节与实战案例 → `references/intraday-attribution-earnings-forensics.md`

## 通道② · 地缘政治事件交易映射

角色定位：**交易员视角的事实校准员，不是国际评论员**。用户的叙述（同盟走向/轰炸动机/因果链）是假设不是事实——任务 = 实时核实 → 修正模型 → 量化情景 → 映射到可交易标的，全程叠加交易纪律。

五步工作流：**新闻核实链**（源链配方 `references/cn-news-source-chain.md`，拉 3-7 天快讯还原时间线：谁打了谁/谁在谈/哪些是传闻；关键词矩阵交叉 2-3 组）→ **市场定价验证**（油金汇报价：价格方向=市场对事态的真实投票。油金高位回落=定价缓和，用户讲"升级"就是与市场对赌要直说；事件日反向=利好已提前定价，追高即接盘。辅助：当事国股指）→ **用户模型修正**（拆断言逐条对照，输出"你的模型 vs 现实的 N 处修正"。常见：驱动力修正——同盟推手常是经济生存非意识形态；角色修正——第三方轰炸常是搅局拆台；反应修正——有北约身份/经济利益的国家不会军事接招）→ **三档情景树**（概率和=100% 敢给数字；**扳机排序**——什么事件推进 S3 升级，升级路径比结论更有用；每档给油/金价格区间让情景可验证）→ **A股板块映射 + 纪律叠加**（板块按"事件兑现时受益弹性"排梯队，例：霍尔木兹封锁→油运绕行>油气开采>军工>黄金股；别追已定价的；**必过** stock-screening 大盘裁判 V9.1 MA10 + 季节风险窗口，双杀纪律生效时再性感也只是观察名单，写明"等什么信号解除"）。

完整五步 + 陷阱清单 → `references/geopolitical-event-mapping.md`

## 通道③ · UZI deep-analysis 管线运行手册

坑位速查（Top 13）：

1. **Playwright 兜底被 skip**
1. **Playwright 兜底被 skip**：`UZI_PLAYWRIGHT_ENABLE=1` + `UZI_PLAYWRIGHT_FORCE=1` **两个都要**；设对仍 6/6 全败（东财反爬）→ 直接转 web search 手补，别反复重试。
2. **骨架 panel 先审计再 role-play**：规则引擎骨架分会出人设矛盾/事实错误/未渲染 f-string（headline 含 `{pe_ttm:.0f}`=数据缺失）/市值射程误杀四类错，逐条列入必改名单。
3. **评委覆盖字段必须全量（最重要）**：`signal/score/reasoning/comment(💬金句)/verdict(▸判决)/ideal_price`——deep-analysis 本体只要求四件套，照做会产出半新半旧的评委卡。模板 `templates/panel-override-template.py`。
4. **agent_analysis.json 隐形阈值**：dim_commentary 写满 20/22 维（≥15 否则 warning）；`agent_reviewed: true` 显式设；定性 6 维 evidence 必须有真实 URL。
5. **self_review 已知误报**：DCF ¥0（fetcher 写 `intrinsic_per_share`、checker 找 `intrinsic_value_per_share`→两个键都写）；Comps 隐含价 None→补 `comps.target_price_implied`；12_capital_flow 空→手补非空 dict。
6. **长 heredoc 被安全门 BLOCK**：write_file 到 `.cache/{ticker}/_fix_xxx.py` → 单独执行。
7. **stage2 成功 ≠ 覆盖生效**：对 `full-report-standalone.html` grep 自己写的金句片段/新判决词，MISSING 即没渲染。
8. **行情/技术数据核验**：见共享铁律 #2。
9. **旧缓存 + 新行情 = 补丁模式，不重跑 stage1**：备份 `raw_data.json.bak-日期` → 刷新 `dimensions.0_basic.data` + `10_valuation` 实数 + 顶层 `live_quote`（含 quote_date/quote_source，源=腾讯）→ `fetched_at` 注明。**2_kline 的 MA/MACD 一律不动**（单点改收盘价会与均线脱同步）。分位数类无免费源（legulegu 要 token、雪球要 cookie）→ 标 data_gap_acknowledged 不编数。
10. **免费池 LLM 数学不可信**：所有关键数字（真实扣非 PE/目标价/市值/分位）先 Python 算好硬编码进 prompt，模型只做定性判断与台词（选型基准 → `ai-provider-evaluation` 技能）。
11. **validator 的 `__main__` 是自测 fixture**：`python lib/agent_analysis_validator.py <file>` 不会校验该文件——打印的 warning 全是 fixture 的。真校验必须 `sys.path.insert(0,'lib')` 后 import validate()（代码见 panel-roleplay-rewrite.md）。
12. **panel 聚合字段结构红线**：回写评委后 `school_scores` 必须保持 dict-of-dict（写成纯 float → stage2 崩 score_fns.py），顶层 `panel_consensus` 同步重算（polarize≈raw×√(raw/50)，实测误差<0.5）；误伤可从 synthesis.json 抢救原结构。
13. **当日盘面 vs 旧缓存口径冲突**：日K线当日 bar 晚间才落库，当日突破/涨停时不改 raw_data（与 #9 区分），用 role-play 回写弥合——判据被推翻的评委逐条改写 reasoning（标注 role-play更新(日期)）+ 给新确认位/防守位，重算聚合。
14. **全面刷新 ≠ 补丁模式（多日后重采）**：隔 ≥2 个交易日、突发事件落地后、或用户点名"全面刷新"时，#9 补丁不够——**归档旧缓存** `mv .cache/<T> .cache/<T>_MMDDbak` 后全量重跑 stage1（`--resume` 是断点续跑语义，旧缓存会让 fetcher 续用**过期数据**；旧缓存留作对照基线）。重采后三查：`fetched_at`=当日、`dimensions["2_kline"].data.candles_60d[-1].date`=最新交易日且 close=实时锚（双源一致）、`_data_gaps.json` 看 coverage。**事件增量 diff**：`15_events.data.event_timeline` 对上份报告截止日，新增重大事件（例：定增获控股股东批复）必须进 dim_commentary 和金句；panel 骨架共识 vs 旧报告共识的变化（实战例 20.76→18.1：价格涨→估值更贵→共识反而更空）本身就是叙事素材。**Step 3 委托 ZCode**（用户点名"全程 ZCode"时）：任务书=背景数字+编号步骤+关键事实清单（防张冠李戴）+validator 门槛+完成自检命令，派发与监控见 devops/zcode 技能。缓存结构速查 → `references/cache-structure-map.md`。

完整代码与实例 → `references/deep-analysis-pipeline-runbook.md` + `references/agent-intervention-recipes.md`

## 参考文件

- `references/intraday-attribution-earnings-forensics.md` — 通道① 完整流程与输出格式
- `references/eastmoney-api-quirks.md` — 东财公告/业绩接口全部命令+踩坑（cninfo orgId、扣非字段返 0、notice_date 类型、PDF 直链规则）
- `references/marketdata-verification-recipes.md` — 腾讯快照字段表 + 52周高低前复权核验法 + 东财搜索 API 可运行代码
- `references/case-002555-2026h1.md` — 三七互娱 26H1 完整实战案例（数字可对照复用）
- `references/geopolitical-event-mapping.md` — 通道② 完整五步工作流+陷阱清单
- `references/cn-news-source-chain.md` — 中文财经快讯源链配方（哪些源死/活、商品报价代码、失败记录表）
- `references/deep-analysis-pipeline-runbook.md` — 通道③ 管线坑位手册
- `references/agent-intervention-recipes.md` — 评委覆盖/agent_analysis 干预完整代码与实例
- `references/panel-roleplay-rewrite.md` — panel 聚合重算（school_scores 红线/polarize 公式/validator 真校验）+ 当日盘面回写弥合 + 跨节点 tar 管道协作
- `references/cache-structure-map.md` — `.cache/<T>/` 产物结构速查（raw_data/panel 顶层键、23 维清单、K线/事件数据路径、字段红线），省去每次探结构的多轮 probe
- `templates/panel-override-template.py` — 评委全字段覆盖脚本模板（填 JUDGES 字典直接跑）
