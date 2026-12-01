---
name: global-risk-triage
display_name: 跨市场风险分诊
display_name_en: Global Risk Triage
description: 跨市场危机判定：美股泡沫/海外杠杆雷。Use when 问“X的雷/泡沫是不是爆了”。
description_zh: 跨市场危机判定：美股泡沫/海外杠杆雷。当用户问“X的雷/泡沫是不是爆了”时使用。
description_en: Cross-market crisis triage - US equity bubbles, offshore leverage blow-ups. Trigger on is-this-bubble-about-to-blow questions.
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [macro-risk, softbank, us-equities, crisis-check, qt-gtimg]
---

# 跨市场风险节点体检

## When to Use

用户问海外主体或宏观层面的危机问题：“美股泡沫是不是爆了”“日本软银的雷是不是爆了”。这类问题的正确形状是**压力测试判定**（在爆/没爆/引线烧到哪），不是二值回答，也不是股评。

## 数据通道（无需代理，直连可达）

- 美股/ADR 实时与日K：`qt.gtimg.cn/q=usSFTBY`（美股代码加 `us` 前缀；GBK 必须 iconv；字段序同 A 股，f[3]现价/f[4]昨收/f[30]日期/f[31]涨跌/f[32]涨跌%）——同一 URL 里可逗号并列多只（指数、同行）一次拉完做隔离对照
- 海外主体正股（如东京 9984）：qt.gtimg 无稳定代码，用 web_search 拿高低点序列，再回 ADR 实时价交叉
- 中英双语 web_search 各一轮：中文搜“公司+暴跌/亏损/债务+年月”，英文搜"Company stock month year selloff/margin call/debt"——中文源快、英文源深，只用一边会漏关键事实（如 CDS 利差只在英文财经源里）

## 判定框架（三引线 + 三前置信号）

任何“杠杆押注单一资产”型主体（软银式），拆三根引线逐根点火状态：
1. **集中度**：单一标的敞口 / 集团 NAV——过 30% 即结构性脆弱
2. **杠杆闭环**：质押保证金贷款规模 + 新发债利率 + 现金余额变化——钱是借来的且投的是多年期不流动资产
3. **市场定价**：股价/每股 NAV 折价 + CDS 利差——市场折价本身就是信用评分，折价 >50% = 市场已在定价重大风险

**“还没爆”的三前置信号**（全未触发=承压未爆；任一触发=爆）：
- 质押品大跌触发追加保证金（盯质押股票本身跌幅）
- CDS 冲破上一轮危机区间（软银基准 432bp → 600-800bp）
- 核心持仓估值下调被迫减记

## 计算纪律

- 回撤/反弹/折价/占比一律 terminal python 算，勿心算——杠杆主体的数字组合（万亿日元×亿股×汇率）心算必错
- 股本是软数：用最新公告数并声明误差区间（±5-10%），结论措辞留出该误差不翻转的余量

## 传导映射（用户真实关切：对 A 股意味着什么）

跨境杠杆节点爆 → 融资断流 → 算力资本开支砍单 → A 股光模块/算力链订单。答复末尾必须落到这层：该节点与用户已跟踪的 A 股线（科创50、光模块）的传导路径 + 三个可盯的数（股价阈值/CDS 阈值/下轮融资估值）。

## 输出格式（用户偏好）

结论先行（“雷还没爆，但引线烧了X”）→ 三引线分条实测数字 → “为什么还没爆”论据 → 传导映射 + 盯盘三数。所有价格/比例可溯源到接口或搜索结果；无数据的判断显式标注。
