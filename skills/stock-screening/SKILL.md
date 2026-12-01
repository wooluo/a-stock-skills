---
name: stock-screening
display_name: A股盘前选股V9.1
display_name_en: A-Stock Screening
description: A股盘前选股全流程：V9.1扫描器(MA10单线+资金面因子+评分75-99) → 盘感资金筛选 → 五模型量化增强。回测冠军止盈止损：SL-8%+激活3%+回落0.5%+10天(88笔/80.7%胜率/+300.5%/PF3.58)。旧V9.1参数(TP+4%回落2%→+140%)已被淘汰。输出Telegram格式推荐表。
description_zh: A股盘前选股全流程：V9.1扫描器（MA10单线+资金面因子+评分75-99）→ 盘感资金筛选 → 五模型量化增强。回测冠军止盈止损 - SL-8%+激活3%+回落0.5%+10天（88笔/80.7%胜率/+300.5%/PF3.58），输出推荐表。
description_en: Full pre-market A-share screening pipeline - V9.1 scanner (MA10 single-line, fund-flow factors, 75-99 scoring), capital-flow filter, five-model quant enhancement. Champion exit rules - SL-8% with 3% activation, 0.5% trail, 10-day hold (80.7% win rate, PF 3.…
version: 1.0.0
metadata:
  triggers: 选股, 盘前选股, 跑选股, 扫描, 盘前扫描, 跑一下选股, stock-screening
---

# 盘前选股全流程

## ⛔ 铁律：提供数据，不推荐买卖

**严禁主动推荐具体买卖标的。** 所有输出是"数据参考"，不是"买入指令"。

用户教训（两次真金白银亏损）：
- **浪潮信息(000977)** @73.23 — AI推荐导致大亏
- **三一重工(600031)** 成本19.66→18.88 — 用户听信AI分析买入，亏近2万

输出中用"关注"/"纳入观察"等措辞，**永远不用"推荐买入"/"建议买入"**。最终决策权归用户。当用户问"要不要买"时，只给数据（评分/资金流/五模型），让用户自己判断。

## 盘中实时选股（盘感选股）

触发词：「盘感选股」「现在选股」「筛选」「尾盘还能买什么」「再选下股票」

盘中根据实时行情动态筛选。与盘前V9.1扫描互补：V9.1用本地脚本跑历史K线，盘中选股用新浪排行API拉当日实时数据+本地缓存评分。

**完整技术方案详见** `references/live-screening.md`（含新浪HQNodeData API格式、字段说明、初筛过滤代码、L1评分体系、尾盘买入专用参数）。

核心流程：①大盘裁判（新浪sh000001确认MA方向）→ ②市值前1000白名单 → ③拉涨幅排行（拉到涨幅<1.8%为止，**按code去重**）→ ④初筛（涨幅2-9.5%/额>1亿/市值30-500亿/换手2-15%+白名单）→ ⑤K线评分（L1满分75：量比25+RSI25+5日涨幅15+趋势10；**先验本地缓存新鲜度，陈旧则腾讯现拉90日K线含今日盘中bar**）→ ⑥输出★★★甜点区+🥈次优区

**一键脚本**：`scripts/live_screen_stdlib.py`（纯stdlib，2026-08-27实跑验证）——季节风险+大盘裁判+白名单+去重排行+腾讯现拉K线+量比盘中时间校正+L1评分一条龙，结果存 `/tmp/live_screen_result.json`。

**⚠️ 尾盘买入专用筛选（14:30后）**：涨幅上限收紧到0-5.5%（追高风险），PE>150扣分，20日趋势因子加分。详见reference文件。

**注意**：盘中多次跑排名变化大=市场分歧，尾盘跑最稳。不要复用缓存数据，每次重新拉实时行情。

## 盘前推演（快速大盘+持仓诊断）

触发词：「盘前推演」「现在好了么」「能不能买」「要不要空仓」

用户高频场景：快速判断当前大盘状态 + 持仓是否该持有/清仓。

**执行步骤**：

1. **拉上证K线算MA**（腾讯日K接口）：
```python
url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,2026-05-01,2026-06-11,30,'
# 注意：日期参数要覆盖最近，结束日期写当天或明天
# 解析 data['data']['sh000001']['day']（注意key是'day'不是'qfqday'）
closes = [float(k[2]) for k in klines]
ma5 = sum(closes[-5:])/5; ma10 = sum(closes[-10:])/10; ma20 = sum(closes[-20:])/20
```

2. **判定规则**：
   - V9.1：现价 > MA10 → 可操作；否则空头不开仓
   - V3-CHAMPION：现价需在4MA(MA5/MA10/MA20/MA60)中≥3条上方
   - 大盘空头 + 用户问"要不要空仓" → 直接回答"是的，空仓"

3. **持仓实时行情**（腾讯批量API）：
```python
# sz前缀(0/3开头) / sh前缀(6/5开头)
url = f'https://qt.gtimg.cn/q={prefix}{code}'
# 解析GBK，parts[3]=现价，parts[32]=涨跌幅%，parts[49]=量比
```

4. **逐票评价**：每只持仓算盈亏% + 技术面状态(均线/RSI) + 策略建议

**输出格式**（Telegram纯文本对齐）：
```
大盘信号:
  上证: 4010.03
  MA5:  4027.77  ❌
  MA10: 4053.26  ❌
  V9.1: 空头不开仓

持仓:
  股票      现价    成本    盈亏     判定
  ─────────────────────────────────────
  XXX      xx.xx   xx.xx   +x.x%    建议
```

**⚠️ 关键JSON解析陷阱**：`position.json`的结构是 `{"broker":"首创证券","positions":[...],"closed":[...]}`，不是裸数组！取持仓要 `data['positions']`，不是直接遍历data。

## ⛔ 用户选股纪律：市值前1000过滤

**用户明确要求：只在市值排名前1000只股票里筛选，后面的垃圾票一律不碰。**

原因：市值排名1000以后的票流动性差、易被操纵（"纯烂壳子"），正是"无人区"重灾区。第1000名市值约195亿，这个门槛过滤掉了绝大多数微盘垃圾股。

**实现方式**：在V9.1扫描器输出结果后，用市值前1000名单做白名单过滤。或直接修改扫描器只扫前1000。详见 `references/top1000-marketcap-filter.md`（含新浪API获取方法、东财IPv6坑、完整脚本说明）。可直接运行的扫描脚本：`scripts/v91_top1000_scan.py`。

## ⛔ 铁律：市值前1000过滤（2026-08-06新增）

**用户明确要求：选股只在前1000只（按总市值排名）里筛选，后面的小票一律不碰。**

理由：排名1000以后的票流动性差、易被操纵，正是"无人区"重灾区（纯烂壳子）。第1000名约市值195亿，门槛不低。

**实现**：所有扫描器（V9.1/V8.3/盘感）在遍历K线缓存之前，先用新浪排行API拉取市值前1000名单，只对该名单内的票评分。详见 `scripts/v91_top1000_scan.py`。

**市场名单获取方式**：
```python
# 新浪排行API — 按总市值(mktcap)降序，可靠
import json, urllib.request, time
all_stocks = []
for page in range(1, 11):  # 10页 × 100 = 1000
    url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           f'Market_Center.getHQNodeData?page={page}&num=100&sort=mktcap&asc=0'
           f'&node=hs_a&symbol=&_s_r_a=sort')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn'})
    resp = urllib.request.urlopen(req, timeout=10)
    items = json.loads(resp.read().decode('utf-8'))
    for item in items:
        all_stocks.append({'code': item['code'], 'name': item['name'], 'mktcap': item.get('mktcap',0)})
    time.sleep(0.3)
# mktcap 单位=万元，/10000=亿元
```

⚠️ **东方财富 push2 API不可靠**（IPv6连接被服务端断连，Python urllib报 `RemoteDisconnected`）。即使 `curl -4` 强制IPv4也返回空。新浪排行API稳定可靠，优先使用。

## 流程

### 第0步：四季风险日历检查（季节性过滤层）

在跑任何扫描器之前，先检查当前日期是否落在四个高风险窗口期内。**这是大盘MA过滤之上的最高优先级风控层。**

| 窗口 | 时间范围 | 核心风险 | 操作规则 |
|------|----------|----------|----------|
| 钱荒节 | 12/15~1/5 | 银行回笼+公募锁仓+私募赎回+游资休息，流动性真空 | **只允许清仓/减仓，禁止新建仓**。非核心主线全部清仓 |
| 业绩杀 | 4/15~4/30 | 年报+一季报截止，差生最后交卷，戴维斯双杀 | **禁止买入未披露财报的题材股**。已披露且超预期的可观察 |
| 验真杀 | 8/15~8/31 | 中报证伪上半年故事，机构不计成本出货杀估值 | **去弱留强**。只留中报超预期龙头，跟风杂毛全部清理 |
| 获利杀 | 10/25~11/10 | 三季报落地，机构保利润离场调仓，主动性撤退 | **不博反弹**，主力撤退期空仓等调整结束 |

**实现方式（Python）**：
```python
from datetime import date

def get_seasonal_risk(today=None):
    """返回当前季节性风险等级。None=安全, tuple=(窗口名, 规则)"""
    if today is None:
        today = date.today()
    m, d = today.month, today.day

    if (m == 12 and d >= 15) or (m == 1 and d <= 5):
        return ("钱荒节", "禁止新建仓，非核心主线清仓")
    if m == 4 and d >= 15:
        return ("业绩杀", "禁止买入未披露财报的题材股")
    if m == 8 and d >= 15:
        return ("验真杀", "去弱留强，只留中报超预期龙头")
    if (m == 10 and d >= 25) or (m == 11 and d <= 10):
        return ("获利杀", "不博反弹，空仓等待")
    return None
```

**叠加规则**：
- 季节风险 + 大盘空头 = **双杀，必须空仓**（杀伤力倍增）
- 季节风险 + 大盘多头 = **收缩操作**（减仓+提高评分门槛到90+，只做最强龙头）
- 当前窗口期输出中必须标注：`⚠️ 当前处于[窗口名]风险期（X月X日~X月X日）`

### 第1步 & 第2步：可并行（互不依赖）

**第1步：大盘裁判 + V9.0技术+资金面扫描**
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/buy_scanner_v9.py full
# V8.3原版仍然可用: python3 scripts/buy_scanner.py
```
- **V9.0** (2026-06-10)：大盘MA10单线过滤 + 资金面因子(量价背离/恐慌反转/悄然吸筹) + 80-99分 + 高波动中小盘 + 满仓TOP 1
- 输出：🎯 V9.0 精选推荐（评分80-99 / 资金面增强 / 满仓TOP 1）
- **大盘空头（MA10下方）→ 不一刀切空仓，需资金面信号≥0.5才可开仓**
- 候选池：仅高波动中小盘（~1023只）
- 结果保存到 `data/buy_candidates.json`（含 `version: V9.0`、`market_action: 空头/可操作`、`top_picks`、`fund_factor`、止盈止损参数）
- **V9.0 回测**：2026-01至今13笔/85%胜率/+55.07%/空头10笔/80%胜率

**第2步：盘感资金筛选（主力跟庄反散户）**
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/retail_flee_screener.py
```
- 3轮问财查询：5日+20日主力净流入 / 超跌+主力抄底 / 突破MA20+主力
- 交叉打分排序
- **波动率过滤**：年化波动率<30%的大白马自动过滤（如歌尔股份）
- ST股标注⚠️
- 结果保存到 `data/retail_flee_screener.json`

### 第3步：五模型量化增强（对V7.1 ★★★ Top20）
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/quant_enhance.py --all-candidates
```

五模型说明：
1. **GARCH(1,1)** → 动态止损/止盈/移动止盈（基于预测波动率分段映射）
2. **HMM(3状态)** → 强势/震荡/弱势（GaussianHMM，60日窗口）
3. **Kelly(quarter + 肥尾惩罚)** → 最优仓位（μ/σ² × 肥尾惩罚 × ÷4），肥尾惩罚=min(K/20, 0.5)，⚠️不要用CF-Kelly（方向错误）
4. **PCA** → 偏多/偏空（11维技术指标降维，PC1 Z-score判断）
5. **量价背离** → 威科夫5状态（放量突破/量价齐升/放量滞涨/缩量下跌/缩量蓄势）

### 第3b步（可选）：对持仓跑五模型
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/quant_enhance.py --holdings
```

### 第4步：主力资金流向采集（持仓/候选必跑）
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/capital_flow_fetch.py --holdings
# 或指定代码：
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/capital_flow_fetch.py 002465 301626
```

数据源：东财 datacenter-web `RPT_DMSK_TS_STOCKNEW`（走代理127.0.0.1:11081）

关键字段：
- `PRIME_INFLOW` — 主力净流入（元），正=主力买入，负=主力卖出
- `SUPERDEAL_INFLOW/OUTFLOW` — 超大单流入/流出
- `BIGDEAL_INFLOW/OUTFLOW` — 大单流入/流出
- `BUY_SUPERDEAL_RATIO` — 超大单买入比
- `RATIO` / `RATIO_3DAYS` / `RATIO_50DAYS` — 主力增仓占比（今日/3日/50日）
- `TOTALSCORE` — 东财主力评分（满分100）
- `FOCUS` — 关注度

输出表格格式：
```
代码     名称      主力净流入   超大单买   大单买    增仓比   3日比   评分   关注
─────────────────────────────────────────────────────────────────────────
301626  苏州天脉  🔴 -0.21亿   4.01亿    3.48亿   61.7%  63.5%  72.0   72
600580  卧龙电驱  🟢  0.33亿   7.05亿   13.06亿   40.6%  42.2%  71.2   93
```

**资金面信号判定规则**：
- 🔴 **主力出逃**：PRIME_INFLOW < 0 且 |PRIME_INFLOW| > 成交额×3%
- 🟢 **主力吸筹**：PRIME_INFLOW > 0 且 RATIO > 40%
- ⚠️ **分歧**：PRIME_INFLOW正但RATIO下降（主力净流入但增仓比缩小=高位分歧）
- 🔵 **观望**：PRIME_INFLOW接近0（中性）

**⚠️ 数据源优先级**：东财API（push2his/datacenter-web）有数据延迟，同花顺/指南针实时截图为准。三个数据源口径不同（同花顺主力净流入口径 > 东财API口径），方向一致即可确认趋势。当用户报告数据与API不符时，以用户截图数据为准，不要花时间自证。

**⚠️ 同花顺"散户数量"指标**（非股东户数）：
- 是交易结构相对强弱指标，不是股东人数（股东户数不可能是负数）
- **负值 = 散户卖出积极 / 筹码向少数人集中（吸筹信号）**
- **正值 = 散户买入积极 / 筹码分散（派发信号）**
- 绝对值越大信号越强
- 读法：散户数量负且大 + 主力净流入 = 洗盘集中信号 ✅
- 误区：不要把"散户数量-40.88"读成"散户减少40.88%"，它是方向+强度的比值指标

### 第3c步（可选）：对盘感Top股或指定股票跑五模型
```bash
# 注意：多代码用逗号分隔，不是多个--code
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/quant_enhance.py --code 300394,002049,300475
```

## 关键机制

### Kelly 仓位计算
- 公式：`f* = μ / σ²`（连续Kelly），再乘 `(1 - 最大回撤罚金)`
- **肥尾惩罚**：`penalty = min(超额峰度K / 20.0, 0.5)`，K=0无惩罚，K=4惩罚20%，K=10惩罚50%
- **⚠️ CF-Kelly已证明方向错误**：VaR≠σ不能替换分母；CF调整ratio≈0.93反而放大仓位；是no-op
- **Quarter-Kelly**（÷4）作为推荐值（行业惯例）
- HMM折扣：强势×1.0 / 震荡×0.7 / 弱势×0.3
- 峰度截断上限20（防涨停日峰度爆炸）
- 示例：满坤科技 全Kelly=121.8% → quarter=30.4% → HMM强势不打折=30.4%

### 评分体系（满分100，5×20）
| 模型 | 满分 | 标准 |
|------|------|------|
| HMM | 20 | 强势20/震荡10/弱势3 |
| Kelly | 20 | ≥12%=20/≥5%=12/>0=6/零=0 |
| PCA | 20 | 强势多头20/偏多15/中性8/偏空3/空头0 |
| GARCH | 20 | 适波(20-45%)20/低波12/高波5 |
| 量价 | 20 | 突破18/齐升15/蓄势14/正常10/出货4/下跌3 |

### 矛盾惩罚
- HMM强势但PCA偏空，或HMM弱势但PCA偏多 → **-15分**

### 量价威科夫5状态
| 状态 | 条件 | 得分 |
|------|------|------|
| 🟢放量突破 | 5日涨>3% + VR>1.5 | 18 |
| 🟢量价齐升 | 5日涨>1% + VR>1.1 | 15 |
| 🔵缩量蓄势 | 5日平 + VR<0.8 | 14 |
| 🔵缩量洗盘 | 5日跌2-5% + VR<0.7 | 12 |
| ⚪正常 | 其他 | 10 |
| 🟡放量滞涨 | VR>1.3但价不涨 | 4 |
| 🟡量增价滞 | VR>1.2但价微跌 | 3 |
| 🔴缩量下跌 | 5日跌>1% + VR<0.8 | 3 |
| 🔴放量暴跌 | 5日跌>3% + VR>1.5 | 2 |

## 输出格式（Telegram）

**⚠️ 用户明确偏好：纯文本对齐表格，用 `──────` 做分隔线。不要用 markdown 管道表格，不要用 ╔══╗ box-drawing 框。**

用户认可的标准格式（五模型+主力资金合一表）：
```
  🏆 综合排名（五模型 + 主力资金）
  =======================================================
  🔥  1. 苏州天脉(301626)  评分80/100  🐂强势  止损16.7%  止盈25.0%  主力-0.21亿  增仓61.7%  3日63.5%  东财72.0  🔴出逃
  🔥  2. 满坤科技(301132)  评分75/100  🐂强势  止损19.7%  止盈29.6%  主力0.06亿  增仓25.9%  3日26.8%  东财63.0  ⚠️温和
  ✅  3. 露笑科技(002617)  评分67/100  🐂强势  止损17.4%  止盈26.1%  主力0.28亿  增仓39.6%  3日38.6%  东财70.5  ⚠️温和
```

每行字段：评级 序号. 名称(代码) 评分xx/100 HMM状态 止损xx% 止盈xx% 主力xx亿 增仓xx% 3日xx% 东财xx.x 信号emoji

信号列：🟢吸筹(主力净入>0&增仓>40%) / ⚠️温和(净入>0但增仓≤40%) / 🔴出逃(净入<0)
评级：🔥≥75 ✅≥60 ⚠️≥45 🔶≥30 🔴<30

**单独的资金面查询**（capital_flow_fetch.py）：用每只股票一个卡片块格式：
```
**000829**
  • 名称: 天音控股
  • 主力净流入: -0.55亿
  • 超大单买: 0.23亿
  • 大单买: 0.70亿
  • 增仓比: 27.8%
  • 3日比: 24.5%
  • 评分: 56.2
  • 关注: 73
  • 信号: 🔴出逃
```

### 格式禁忌（用户已多次纠正）
- ❌ 不要用 markdown `| 表头 | 表头 |` 管道表格 — Telegram渲染乱
- ❌ 不要用 ╔══╗ ╚══╝ Unicode制表符框 — 手机上对不齐
- ❌ 不要把资金面和五模型分成两张表 — 用户要求合一
- 所有内容在一个代码块中，不用markdown表格

## 评级阈值
- 🔥强烈推荐 ≥75分
- ✅推荐持有 ≥60分
- ⚠️谨慎观望 ≥45分
- 🔶弱势关注 ≥30分
- 🔴危险信号 <30分

## 实时行情数据源

盘中获取实时行情的可靠方式（按优先级）：
1. **新浪行情API** — 最稳定，需Referer头
   ```python
   url = f'https://hq.sinajs.cn/list={codes}'  # codes: sz002465,sh600036
   req = urllib.request.Request(url, headers={'Referer': 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0'})
   # 返回GBK，字段逗号分隔: [0]名称 [2]昨收 [3]现价 [4]最高 [5]最低 [8]成交量(手) [9]成交额(元)
   ```
2. **腾讯行情API** — 盘中可能被限制（返回空数据），竞价期间更可靠
3. **东方财富push2** — 直连被封(502)，需走HTTP代理 `127.0.0.1:11081`

## thsdk 环境配置

thsdk 使用真实账号（非guest），环境变量已配在 `~/.bashrc`：
- `THS_USERNAME` / `THS_PASSWORD` / `THS_MAC` — 同花顺账号
- 连接方式：`ths = thsdk.THS({'username': os.environ['THS_USERNAME'], 'password': os.environ['THS_PASSWORD'], 'mac': os.environ.get('THS_MAC', '')})`
- `ths.connect()` 后再调 `ths.wencai_nlp(query)`
- 所有脚本必须 `env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY` 清代理
- 盘后16:00+实测可连（连接失败重试1-2次即可）
- 限频250ms/次，批量查询加 `time.sleep(1)`

**⚠️ THS_* 环境变量在非交互shell中不可用**：`~/.bashrc` 开头有 `[ -z "$PS1" ] && return` 守卫，terminal工具启动的是非交互shell，不会加载这些变量。

**解法A（推荐）：`bash -i -c` 强制交互模式**
```bash
bash -i -c 'env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 your_script.py'
```
`-i` 触发交互模式，绕过 `.bashrc` 的PS1守卫，THS_*变量自动加载生效。不会被安全系统拦截密码。

**解法B（备选）：inline传入**
```bash
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
  THS_USERNAME=18602295152 THS_PASSWORD=*** THS_MAC=56:9e:7a:fb:4a:0f \
  python3 your_script.py
```
注意：明文密码在命令字符串中可能被安全系统拦截。优先用解法A。

## 概念股筛选（thsdk问财）

触发词：「XX概念股」「XX板块」「筛选XX概念」

用问财NLP按概念标签筛选，与V9.1技术面/盘感资金面互补。

**流程**：
1. `ths.wencai_nlp("新质生产力概念股，非ST，非停牌，今日涨跌幅大于0，流通市值大于20亿，换手率大于2%，按今日涨跌幅从大到小排序")`
2. 解析返回数据，跑五模型量化（用本地K线缓存）
3. 大盘空头时只观察不推荐

**⚠️ 返回字段格式（2026-07-31确认）**：
- `股票代码`: `"300364.SZ"` 或 `"688168.SH"` — 必须用 `code.split(".")[0]` 提取纯数字
- `股票简称`: 直接字符串
- `最新价`: 字符串，需 `float()`
- `涨跌幅:前复权[20260731]`: 字符串，含日期后缀，需 `float()`
- `换手率[20260731]`: 同上
- `a股市值(不含限售股)[20260731]`: 浮点数（元），需 `/1e8` 转亿
- `所属概念`: 逗号分隔的概念列表字符串

**概念筛选常用模板**：
```
"新质生产力概念股，非ST，非停牌，今日涨跌幅大于0，流通市值大于{min_mv}亿，换手率大于{min_turnover}%，按今日涨跌幅从大到小排序"
"AI算力概念股，近5日涨幅大于0，近5日主力净流入大于0，非ST，流通市值大于30亿，按近5日涨幅从大到小排序"
"低空经济概念股，突破20日均线，量比大于1.5，非ST，非停牌，按量比从大到小排序"
```

**与大选股流程串联**：概念筛选出候选池 → 五模型量化排序 → 大盘4MA/MA10过滤 → MA60位置验证 → 输出观察列表。大盘空头时只列数据不加"推荐"措辞。

## 事件驱动板块快查

触发词：「XX大会」「XX发布会」「XX峰会」「XX展会」「指数检讨」+ 任意事件短语。

用户丢一句事件名（如「北京机器人大会」）时，不跑扫描器，10分钟内输出三件套：**事件卡片（日期/地点/主题/看点，算倒计时）+ 板块实时快照（腾讯API one-liner）+ 交易视角（兑现时间表）**。

**完整工作流详见** `references/event-catalyst-quickcheck.md`，包含：
- **中文事件搜索fallback链**（2026-08-17实证）：Bing国际版对中文事件查询返回垃圾、百度触发captcha → **首选360搜索(so.com)或直接猜官网域名**；官网首页常纯图片无文本，事实在 `/news/` 列表页文章正文里
- 腾讯行情curl one-liner + `~`分隔字段表（$33涨跌/$38成交额/$40PE），`tr ';' '\n'` 后必须 `grep '='` 滤空行，港股成交额字段不可信
- 分层规则：成交额<10亿排除（章盟主纪律）、PE显式标注、会前抢筹判断、开幕日量能观察窗（缩量高开=诱多）、事件撞宏观日历的时间线叠加
- 事件交易启发式：传闻阶段买入/落地兑现小心回吐、被动调仓资金不是基本面逻辑、数据落地按预期差应对

---

## ⚠️ thsdk heredoc引用陷阱

`bash -i -c` 内嵌Python heredoc时，bash的三层引号嵌套极容易出错：
- `bash -i -c 'python3 -c "..."` 中字符串内的引号会被bash层消费
- heredoc `<<'EOF'` 在 `bash -i -c` 内部行为不稳定
- Python f-string嵌套在shell字符串内更易炸

**可靠方案**：先将Python脚本写入 `/tmp/xxx.py`（用 `write_file` 工具），再用：
```bash
bash -i -c 'env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 /tmp/xxx.py'
```
避免在bash内嵌任何Python代码。thsdk脚本较复杂时（循环/字典/异常处理），此方案100%可靠。

---

## 依赖
- `thsdk` — 同花顺问财NLP查询（盘感筛选+筹码集中度+概念股筛选）
- 注意thsdk返回的`股票代码`字段格式为`"300364.SZ"`或`"688168.SH"`，需`code.split(".")[0]`提取纯数字。概念股筛选和筹码集中度查询均返回此格式
- `arch` — GARCH模型
- `hmmlearn` — HMM模型
- `sklearn` — PCA + StandardScaler
- `numpy`, `pandas` — 基础数据处理
- K线数据目录：`~/oddindicators/data/klines_cache/`

**台式机venv环境问题**

台式机 `~/oddindicators/.venv/` 是空Python 3.14环境（无pip/pandas），`buy_scanner_v9.py` 无法直接运行。

**变通方案A**：用纯stdlib V9.1扫描脚本（已打包到skill下）：
```bash
# 全市场扫描（原版，无市值过滤）
cd ~/oddindicators && python3 ~/.hermes/skills/dogfood/stock-screening/scripts/v91_scan_stdlib.py
# 仅市值前1000扫描（用户铁律，自动拉新浪市值排名）
cd ~/oddindicators && python3 ~/.hermes/skills/dogfood/stock-screening/scripts/v91_top1000_scan.py
# 个股五模型分析（纯stdlib，支持代码或中文名）
cd ~/oddindicators && python3 ~/.hermes/skills/dogfood/stock-screening/scripts/stock_5model_stdlib.py 002555 300277
cd ~/oddindicators && python3 ~/.hermes/skills/dogfood/stock-screening/scripts/stock_5model_stdlib.py 三七互娱 汽轮科技
```

**变通方案B**：内联Python直接读K线缓存做V9筛选，不依赖pandas：
```python
import json, os
cache_dir = os.path.expanduser('~/oddindicators/data/klines_cache')
# 每只股票: {code}.json → {"code":"300576","name":"容大感光","klines":[{"date":"2026-06-09","open":...,"close":...,"high":...,"low":...,"vol":...,"amount":...}]}
# ⚠️ 字段兼容：vol(手数) 或 volume(股数)，amount可能为0（新格式无amount字段）
```

### K线缓存JSON格式

每个文件 `data/klines_cache/{code}.json` 结构：
```json
{
  "code": "300576",
  "name": "容大感光",
  "klines": [
    {"date": "2026-01-02", "open": 38.5, "close": 39.2, "high": 40.1, "low": 38.0, "vol": 1234567, "amount": 48321000},
    ...
  ]
}
```
字段：`date`(YYYY-MM-DD), `open`, `close`, `high`, `low`, `vol`(成交量手,1手=100股) 或 `volume`(成交量股), `amount`(成交额元,新格式可能缺失)。

**⚠️ 字段名不一致陷阱**：不同数据源写入时字段名不统一（旧格式用 `vol` 手数+`amount`，腾讯API新格式用 `volume` 股数且无 `amount`）。读取时必须兼容两种，参考 `get_vol()`/`get_amount()` 函数或直接使用 `scripts/v91_scan_stdlib.py`。

**⚠️ 关键陷阱：字段名不一致**

不同数据源写入时字段名不统一：
- 旧格式：`vol`（手数，1手=100股）+ `amount`（成交额元）
- 新格式（腾讯API写入）：`volume`（股数），**无 `amount` 字段**

读取时必须兼容两种：
```python
def get_vol(k):
    """获取成交量（股数）"""
    v = k.get('volume')   # 新格式：股数
    if v and v > 0: return float(v)
    v = k.get('vol')      # 旧格式：可能是手数
    if v and v > 0: return float(v) * 100
    return 0

def get_amount(k):
    """获取成交额（元），无amount字段时从成交量估算"""
    a = k.get('amount')
    if a and a > 0: return float(a)
    vol = get_vol(k)
    close = float(k.get('close', 0))
    if vol and close: return vol * close
    return 0
```

量比计算必须用 `get_amount` 或 `get_vol`，不能直接读 `amount`（新格式记录amount=0）。

### 第0步（可选）：筹码集中度筛选

捕捉70%筹码集中度骤降 + 放量上涨的主力吸筹信号。详见 `cyq-concentration-screener` 技能。

**方式A：问财NLP（✅ 推荐，数据真实准确）**

通过thsdk获取问财真实筹码集中度，绝对值准确。盘后16:00+可用。

三种筛选模式（查询模板详见 `cyq-concentration-screener/references/wencai-queries.md`）：
- **天通模式**：昨日c70>5%→今日c70<5% + 放量上涨（突发收敛，~12只）
- **持续收敛**：5日前c70>8%→今日c70<6% + 放量上涨（温和吸筹，~24只）
- **绝对低位**：c70<5% + KDJ金叉 + 成交>1亿（宽范围初筛，~21只）

```python
import thsdk, os
ths = thsdk.THS({'username': os.environ['THS_USERNAME'],
                  'password': os.environ['THS_PASSWORD'],
                  'mac': os.environ.get('THS_MAC', '')})
ths.connect()
result = ths.wencai_nlp('昨日70%筹码集中度大于5%，今日70%筹码集中度小于5%，非ST，非停牌，今日涨跌幅为正，今日成交额大于昨日成交额')
# result.data → list[dict]，key格式: 集中度70[YYYYMMDD]，需前缀匹配
```

**⚠️ 问财web接口已封**（`iwencai.com` 返回 `Nginx forbidden`），只能通过thsdk。
thsdk限频250ms/次，批量查询加 `time.sleep(1)`。

**方式B：CYQ自算筛选器（⚠️ 辅助备用，绝对值不准）**

```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
  python3 scripts/cyq_screener.py
```

**⚠️ 自算CYQ绝对值失真率67%**（12只交叉验证仅3只匹配问财真实值）。
只能用于趋势方向判断（上升/下降），不能用于绝对阈值筛选。
当thsdk不可用时作为备用。

**与V7.1/盘感交叉**：提取返回的代码，与 `data/buy_candidates.json` 和 `data/retail_flee_screener.json` 求交集。

**建议用法**：
- 问财跑三种模式找出候选池 → 与V7.1★★★交叉 → 筹码收敛的优先建仓
- 作为V7.1候选中的辅助排序因子，或盘后独立扫描次日关注池
- 问财返回的`集中度70`/`集中度90`字段名包含日期后缀`[YYYYMMDD]`，需用前缀匹配

## 持仓更新

当用户报告盘中交易后，立即更新持仓。详见 `references/holdings-update-workflow.md`：
- 加仓用加权平均成本
- 清仓从列表移除
- 必须重新拉实时行情验证
- 更新记忆中的持仓条目

## ⚠️ 关键陷阱

### ⚠️ 关键陷阱

### 东财push2 API IPv6连接被断（2026-08-06确认）

东财 `push2.eastmoney.com` 的域名同时解析IPv4和IPv6地址。Python urllib和curl默认优先IPv6，但东财IPv6端点经常返回空响应（`Remote end closed connection without response`）。

**现象**：`curl -s` 能正常返回JSON，但Python `urllib.request.urlopen()` 报 `RemoteDisconnected`。

**根因**：Python优先走IPv6（`240e:e1:...`），东财IPv6端点不稳定。

**解法**：
- curl方案：加 `-4` 强制IPv4（但偶尔也被限流502）
- **推荐方案**：用新浪排行API替代东财获取市值排名（见下条）

### 新浪排行API获取市值排名（2026-08-06验证可用）

东财API不稳定时，用新浪 `vip.stock.finance.sina.com.cn` 按总市值降序拉取，稳定可靠：

```python
# sort=mktcap 按总市值降序，asc=0
url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
       f'Market_Center.getHQNodeData?page={page}&num=100&sort=mktcap&asc=0'
       f'&node=hs_a&symbol=&_s_r_a=sort')
# 返回字段: code(6位), name, mktcap(万元!), nmc(流通市值万元), trade(现价)...
# mktcap单位是万元，需 /10000 转亿
```

**⚠️ sort字段陷阱**：
- `sort=mktcap` ✅ 正确按总市值降序（长鑫科技36316亿排第一）
- `sort=nmc` → 按流通市值排序（顺序略不同）
- `sort=marketcapital` ❌ 不按市值排序，返回乱序结果

详见 `references/top1000-marketcap-filter.md`。

### 东财API主力资金数据不准（6/13实证）

东财 `RPT_DMSK_TS_STOCKNEW` 和 `push2his` 接口返回的主力净流入数据**可能与实际严重不符**。

实证案例（隆扬电子301389）：
- 东财API返回：主力净流入 -0.377亿（出逃）
- 同花顺实际：主力净流入 +1.03亿 / 主力买入4.27亿 / 散户减少40.88%
- **结论方向完全相反！API说出逃，实际在吸筹**

**规则**：持仓分析时，东财API数据仅供参考方向，**不能作为唯一依据**。如果API数据与K线走势矛盾（如股价新高但API显示主力流出），必须提示用户以其实时交易软件数据为准。关键决策时直接问用户要同花顺/首创页面的实时数据。

### 代理路由（台式机 clash-verge 7890）

**⚠️ `env -u` 清代理不总是生效**：系统环境变量 `HTTP_PROXY=http://127.0.0.1:7890` 由 clash-verge 注入，`env -u` 在 Python subprocess 中可能无法完全清除。当东财API直连超时但走代理可通时，用 `session.trust_env = True` 或显式指定 `proxies`。

**可靠模式**：
```python
session = requests.Session()
session.trust_env = True  # 自动走系统代理
# 或显式:
proxies = {'http': 'http://127.0.0.1:7890', 'https': 'http://127.0.0.1:7890'}
```

**东财API路由总结**：
- `push2his.eastmoney.com`（资金流日K）→ 需走代理，直连超时
- `datacenter-web.eastmoney.com`（RPT_DMSK等）→ 需走代理
- `hq.sinajs.cn`（新浪行情）→ 直连可通
- `qt.gtimg.cn`（腾讯行情）→ 直连可通

### 腾讯前复权(qfq)价格偏差陷阱
前复权K线的近期价格可能与实时价格**严重偏离**（除权除息后qfq调低历史价格，但近期价格也被连带调整）。
- 实证（2026-08-04东山精密002384）：qfq K线显示现价162.81，但实时行情179.09（涨停），偏差+10%
- **影响**：用qfq数据算MA/RSI/盈亏会得到错误结果
- **解法**：拉K线时同时拉非复权版本（不传qfq参数），用非复权数据验证近期价格；MA计算用qfq无妨（趋势方向一致），但"现价"必须用实时API
- **腾讯API格式**：`param=sz002384,day,start,end,100,qfq`（前复权）vs `param=sz002384,day,start,end,100,`（无参数=非复权）

### ⚠️ 腾讯K线API的key不固定：qfqday vs day（2026-08-06确认）
腾讯前复权K线API返回的JSON中，K线数据的key不固定：
- 传 `qfq` 参数 → key = **`qfqday`**
- 不传参数 → key = **`day`**
- **必须兼容读取**：`raw = data['data'][f'{prefix}{code}'].get('qfqday') or data['data'][f'{prefix}{code}'].get('day')`
- 如果直接用 `['day']` 访问前复权数据，会触发 `KeyError: 'day'`
- 腾讯K线数组格式：`[date, open, close, high, low, vol]`，**通常只有6个字段，没有amount**（需用 vol×close 估算成交额）
- 第6位（vol）在某些版本可能是dict而非数字，需 `isinstance(k[5], (int, float, str))` 防御

### 持仓列表硬编码同步问题
`quant_enhance.py` 和 `capital_flow_fetch.py` 都硬编码了持仓列表。用户调仓后必须同步更新以下位置：
- `scripts/quant_enhance.py` — `holdings = [...]` 出现两处（`--holdings` 分支 + 默认分支）
- `scripts/capital_flow_fetch.py` — `HOLDINGS = {...}` 字典
- `data/portfolio.json` — sell_monitor.py 用的持仓文件（字段是 `positions` 不是 `holdings`）
- **memory中的持仓条目**

漏更新任何一个 = 分析结果用旧持仓，输出错误数据。每次调仓后 grep 确认所有位置。

### 股票代码必须与用户原始输入一致
- 远东传动=**002406**，远东股份=**600869**，这是两只完全不同的股票！
- 用户持仓写的"远东传动2400@8.95"对应002406，之前错写成600869导致价格/盈亏全部算错
- **规则**：遇到名称模糊的股票，必须用新浪行情API验证 `名称+价格` 双重匹配
- 类似易混淆的：卧龙电驱(600580) vs 卧龙电气(同一家但不同叫法)

### 策略版本绝对不能覆盖
- 用户明确要求：创建新策略版本时，**保留原版脚本为独立文件**
- 正确做法：`cp buy_scanner.py buy_scanner_v83.py` → 在新文件上改 → 不动原版
- 错误做法：直接在原文件上patch后再想恢复（git restore会丢失新改动）
- 目的：保留所有版本用于后续对比回测

### 实时行情数据必须每次重新拉
- 不要复用上一轮缓存的数据，盘中价格分钟级变化
- 用户对数据不准非常敏感——"你在胡说"说明信任已受损
- **规则**：每次调仓分析前必须重新调用新浪行情API获取最新价

### 持仓变动后必须同步更新
- 用户盘中操作后，必须立即用新持仓重新计算成本/市值/仓位
- 加仓时用加权平均法算新成本：`新成本 = (原股数×原成本 + 新股数×新价格) / 新总股数`
- 清仓股要从持仓列表移除

## 策略版本管理

**⚠️ 用户要求：每个策略版本必须保留为独立文件，用于后续对比回测。**

当前文件结构（台式机 `~/oddindicators/scripts/`）：
- `buy_scanner.py` — 当前生效版本（V8.3）
- `buy_scanner_v83.py` — V8.3备份（原版，541行）
- `buy_scanner_v9.py` — V9.0主力跟庄增强版（独立文件，604行）
- `backtest_v9.py` — V9.0专用回测脚本（399行）

创建新版本时：
1. 复制当前版本为新文件 `buy_scanner_vX.py`
2. 在新文件上做改动
3. **不动原版文件**（用户明确要求保留）
4. 同步新文件到T490：`rsync -avz ~/oddindicators/scripts/buy_scanner_v9.py t490:~/oddindicators/scripts/`

## 台式机 vs T490 脚本差异

台式机有：
- ✅ `scripts/buy_scanner.py` — V8.3扫描
- ✅ `scripts/buy_scanner_v83.py` — V8.3备份
- ✅ `scripts/buy_scanner_v9.py` — V9.0主力跟庄增强版
- ✅ `scripts/backtest_v9.py` — V9回测
- ✅ `scripts/quant_engine.py` + `scripts/quant_models.py` — 四模型(GARCH/HMM/Kelly/PCA)
- ✅ `scripts/capital_flow_fetch.py` — 主力资金
- ❌ `scripts/big_money_scan.py` — 大资金吸筹扫描（仅T490）

T490有：
- ✅ `scripts/buy_scanner.py` — V8.3扫描
- ✅ `scripts/buy_scanner_v83.py` — V8.3备份
- ✅ `scripts/buy_scanner_v9.py` — V9.0（已同步）
- ✅ `scripts/backtest_v9.py` — V9回测（已同步）
- ✅ `scripts/big_money_scan.py` — 大资金吸筹扫描 v2
- ❌ `scripts/retail_flee_screener.py` — **两台机器都没有**
- ❌ `scripts/quant_enhance.py` — **两台机器都没有**
- ❌ `scripts/capital_flow_fetch.py` — 台式机有，T490无

**策略脚本多节点同步**：当buy_scanner.py或其他策略脚本更新后，需同步到T490和VPS：
```bash
rsync -avz ~/oddindicators/scripts/buy_scanner.py t490:~/oddindicators/scripts/
rsync -avz ~/oddindicators/scripts/buy_scanner.py vps-relay:/root/oddindicators/scripts/
# 验证：ssh t490 'head -10 ~/oddindicators/scripts/buy_scanner.py'
#       ssh vps-relay 'head -10 /root/oddindicators/scripts/buy_scanner.py'
```
⚠️ 技能文件（~/.hermes/skills/）不需要同步——T490/VPS的hermes技能目录不存在，技能由hermes内部管理。

### 大资金吸筹扫描（T490独有 big_money_scan.py）

T490有 `big_money_scan.py`，扫描全市场4967只，输出三类底部信号：
- **A类**: 近期创60日新低（恐慌底，关注后续暴量信号）
- **B类**: 创新低附近暴量吸筹（大资金抄底，按置信度A/B/C分级）
- **C类**: 创新低后反转突破（确认反转，可入场）

```bash
ssh t490 'cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/big_money_scan.py'
```

结果保存到 `data/big_money_signals.json`。
与V8.3候选交叉：提取B类A级(评分≥60)和C类放量✅信号，与buy_candidates.json求交集。
**建议用法**：大盘企稳日，优先关注B类A级+C类放量的交叉股。

### 问财盘感查询（两台机器通用替代方案）

两台机器均无 `retail_flee_screener.py`，需用 thsdk 内联跑问财查询：

```bash
# THS_* 环境变量在非交互shell不可用（.bashrc有交互检查），必须inline传入
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
  THS_USERNAME=18602295152 THS_PASSWORD=*** THS_MAC=56:9e:7a:fb:4a:0f \
  python3 -c "
import thsdk, os
ths = thsdk.THS({'username': os.environ['THS_USERNAME'], 'password': os.environ['THS_PASSWORD'], 'mac': os.environ.get('THS_MAC', '')})
ths.connect()
r = ths.wencai_nlp('近5日主力净流入大于0，近20日主力净流入大于0，非ST，非停牌，今日涨跌幅大于0，流通市值大于30亿，按近5日主力净流入从大到小排序')
for s in (r.data or [])[:20]:
    print(f'{s.get(\"股票代码\",\"\")} {s.get(\"股票简称\",\"\")}')
"
```

三轮问财查询模板：
1. `近5日主力净流入大于0，近20日主力净流入大于0，非ST，非停牌，今日涨跌幅大于0，流通市值大于30亿，按近5日主力净流入从大到小排序`
2. `近5日跌幅大于5%，近3日主力净流入大于0，非ST，非停牌，流通市值大于30亿，按近5日跌幅从小到大排序`
3. `今日突破20日均线，近5日主力净流入大于0，非ST，非停牌，流通市值大于30亿，量比大于1，按近5日主力净流入从大到小排序`

### 量化替代方案（两台机器均用 quant_models.py）

两台机器均无 `quant_enhance.py`（五模型），用 `quant_models.py` 跑四模型（无量价背离）：

```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
  python3 -c "
import sys; sys.path.insert(0, 'scripts')
from quant_models import generate_report
report = generate_report('601138', '工业富联')
print(report)
"
```

注意：`quant_models.py` 数据源优先用 mootdx，备选 akshare。如果 mootdx 不可用，会走 akshare 前复权数据（⚠️ 注意前复权问题）。

### 个股回测最优买入参数（2026-06-01全市场验证）

4938只 × 162组参数精细搜索，夏普2.492。买入条件：**双重MA(MA5>MA20) + 涨幅>2% + 量比>1.8**，卖出：**ATR止损3.5x + ATR止盈4.5x + 移动止盈8%**。

V7.1扫描器(`buy_scanner.py`)用的KDJ+MA60+量比1.2选股逻辑，与回测最优的"双重MA+涨幅+量比"不完全一致。回测参数是**入场后持仓管理**的最优参数，V7.1扫描是**入场筛选**。两者串联使用：V7.1初筛 → 回测最优参数管理持仓。

详见 `quant-volatility-trading` 技能的"个股回测最优参数"章节。

### buy_candidates.json 键名格式

- `data/buy_candidates.json` 的 candidates 键名是 `best`/`good`/`ok`（不是 `★★★`/`★★`/`★`），V8.3 新增字段：

```python
data['version']              # "V8.3-FINAL"
data['market_action']        # "空仓" 或 "可操作"
data['market_data']          # {sh_close, ma5, ma10}
data['top_picks']            # list of TOP 1 精选推荐（空仓时为空列表）
data['overheated']           # list of 90+过热股（不推荐）
data['stop_loss']            # -0.12
data['take_profit_trigger']  # 0.04
data['trailing_stop']        # 0.01
data['max_positions']        # 1
data['position_ratio']       # 1.0
data['candidates']['best']   # 对应 ★★★
data['candidates']['good']   # 对应 ★★
data['candidates']['ok']     # 对应 ★
data['skipped_low_vol']      # 被量比<1.0过滤的股票列表
```

每项结构：`{'code': '000537', 'name': '绿发电力', 'price': 10.98, 'amp': 0.0529, 'score': 80, 'grade': '★★★', 'rsi': 49.8, 'vol_ratio': 1.4, ...}`

### 台式机依赖安装
台式机新环境可能缺依赖，首次跑需安装：
```bash
pip3 install thsdk arch hmmlearn scikit-learn --break-system-packages
```

### V9.1扫描器上证指数显示bug
buy_scanner_v9.py 的"大盘裁判"模块有时显示上证指数为个位数(如11.24)而非实际值(4031.51)。这是K线缓存解析bug（可能读取了涨跌幅字段而非价格字段）。不影响选股结果（MA计算基于相对值），但输出误导。待修复。

### ⚠️ V9扫描器TOP1可能推荐MA60下方股票（6/16实战发现）

**问题**：V9.0/V9.1扫描器只做大盘MA10过滤，**不做个股MA20/MA60过滤**。scanner输出的TOP1精选推荐可能是个股MA60下方的中线空头股。

实证（6/16）：V9.0 TOP1=中岩大地(003001) 评分96 RSI5 量比2.1，但该股在MA60下方（资金面信号区的★级候选几乎全部在MA60下方）。

**铁律**：
1. V9 scanner输出 ≠ 最终推荐。必须作为后处理步骤手动检查每只候选的MA60位置。
2. 在buy_candidates.json中，`candidates.ok`（★级）里的资金面信号股(vp_diverge/panic_reversal)尤其容易在MA60下方——它们是超跌/背离股，天然偏弱。
3. **如果同时执行V3策略**：V3第二道门要求收盘价>MA20且>MA60。必须从V9扫描结果中过滤掉MA60下方的股票后再用V3规则。
4. 甜蜜区(80-89分)的`best`/`good`级候选通常已在MA60上方（因为评分系统给"趋势向上(价格>MA60)"+15分），但不保证——仍需逐只验证。

**正确流程**：V9扫描 → 提取80-89甜蜜区 → 逐只检查MA60位置 → 排除MA60下方 → V3规则执行

### ⚠️ V9.1扫描器大盘方向可能判断错误（6/14实战教训）

**问题**：V9.1输出"市场：多头（大盘MA10上方）"，但实际大盘是空头（上证3987在MA5=3995和MA10=4032双线下方）。

**根因**：
- 扫描器读本地K线缓存，缓存数据可能滞后（最后一条K线日期需检查）
- 6/12单日反弹（3987→4031）让扫描器误判为多头，但趋势仍是空头
- 扫描器的MA计算可能用的是不同周期或复权方式

**铁律**：
1. **跑扫描器之前，先用新浪API实时拉上证确认方向**：
```python
url = 'https://hq.sinajs.cn/list=sh000001'
# 与缓存最后一天对比，确认数据时效性
```
2. **单日反弹回MA上方≠趋势反转**，至少看3天确认
3. **如果手动判断为空头，即使扫描器输出"多头"也必须空仓**
4. 扫描器是工具不是裁判，人才是裁判

### 台式机无quant_models依赖的替代方案（2026-06-11验证）

台式机 `.venv` 为空，`quant_models.py` 需要 `mootdx`/`akshare`（均未装）而无法运行。**五模型量化增强的降级方案**：用本地K线缓存手动计算四项模型替代指标 + 量价背离：

```python
# 从 data/klines_cache/{code}.json 读取K线
# 替代指标：
# - HMM → 简单趋势判断（收盘>MA30×1.05=强势，<MA30×0.95=弱势，否则震荡）
# - Kelly → 60日收益率均值/方差，quarter=全Kelly/4
# - PCA → 多重均线排列打分（>MA5/MA10/MA20/MA60各15分，≥45=偏多，≤15=偏空）
# - GARCH → 20日年化波动率分层（0.2-0.45=适波=20分，<0.45=低波=12分，>0.45=高波=5分）
# - 量价背离 → 威科夫5状态判定（vol_ratio×5日涨跌幅组合）
```

评分体系同 `quant_models.py`（五维各20分，满分100，含矛盾惩罚）。详细实现见上方的session实践，或参考 `references/desktop-quant-fallback.md`。

**⚠️ 注意**：降级方案用本地缓存K线，数据截止到前一日收盘。盘中跑时，今日K线不会影响模型结果。如需盘中数据，先用新浪行情API拉实时行情追加到缓存再跑。

## 注意事项
- 所有脚本必须 `env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY` 清代理
- `python3` = 3.14（台式机），**Python 3.14的f-string不允许嵌套表达式**：`f"{'='*60}"` 会报 SyntaxError，需用 `sep = "=" * 60; f"\n{sep}"` 或直接 `print("=" * 60)`
- THS_* 环境变量在非交互shell（terminal工具）中不可用。用 `bash -i -c 'python3 script.py'` 强制交互模式绕过。不可用用inline env vars可能被安全系统拦截。
- 盘感筛选用的是问财NLP查询（基于最近交易日的资金流向数据），盘前跑也能出结果，但当天盘中资金面会变化，盘后再跑一次更准确
- 盘感与V7.1零交集是正常的（互补逻辑：资金面偏大中盘 vs 技术面偏小盘高波）
- V7.1扫描约3分钟，盘感筛选约2分钟，四模型19只约5分钟
- 第1步和第2步可并行（互不依赖），第3步依赖第1步结果，总耗时约5-8分钟
- 台式机用 `quant_models.py`（四模型），T490用 `quant_enhance.py`（五模型含量价背离）
- 台式机无盘感脚本，需用 thsdk 内联问财查询替代

### 盘中K线缓存实时更新

**问题**：K线缓存最新只到前一个交易日。今天盘中跑量化时，模型用的是昨日收盘数据，不反映今天行情。

**解决方案**：用新浪实时行情API拉今天数据，追加到klines缓存JSON：

```python
# 1. 拉实时行情
import urllib.request, json
url = f'https://hq.sinajs.cn/list=sz301132,sh601138,...'
req = urllib.request.Request(url, headers={
    'Referer': 'https://finance.sina.com.cn',
    'User-Agent': 'Mozilla/5.0'
})
resp = urllib.request.urlopen(req, timeout=15)
raw = resp.read().decode('gbk')
# 解析: fields[0]名称 [1]开盘 [2]昨收 [3]现价 [4]最高 [5]最低 [8]成交量(手) [9]成交额

# 2. 追加到klines缓存
with open(f'data/klines_cache/{code}.json') as f:
    d = json.load(f)
dates = set(k['date'] for k in d['klines'])
if today_str not in dates:
    d['klines'].append({
        'date': today_str,
        'open': float(f[1]), 'high': float(f[4]),
        'low': float(f[5]), 'close': float(f[3]),
        'volume': int(float(f[8])) * 100
    })
    d['fetched_at'] = now_str
    with open(fp, 'w') as f:
        json.dump(d, f, ensure_ascii=False)
```

**⚠️ 但 `quant_models.py` 不读本地缓存！** 它用 mootdx/akshare 拉数据，本地缓存的今天数据不会影响它。如果需要盘中量化，有两个选择：
1. 等收盘后跑（mootdx会自动拉到当天完整数据）
2. 修改 `quant_models.py` 加一个从本地缓存读取的 fallback（待实现）

### thsdk K线拉取 vs 问财

**thsdk在台式机上**：
- `ths.wencai_nlp()` ✅ 可用（TCP连接成功）
- `cache_klines.py` 用的 thsdk K线接口 ❌ 连接失败（"主行情连接失败"）
- K线更新需走腾讯/新浪API，不能依赖 `cache_klines.py`

## 每日推荐回测

每次盘前推演或盘中推荐时，将推荐写入 `~/.hermes/cron/recommendations_latest.json`。
cron job 在每个交易日 15:35 自动回测，推送报告到 Telegram。

详见 `references/daily-backtest.md`（含 JSON schema、mootdx 指数crash解法、脚本逻辑）。

## 推荐回测验证（T+1/T+3 回测）

每次推荐后必须做实证回测，不接受纯理论分析。

### 回测方法论

用推荐日的收盘价作为基准 → 用腾讯API拉后续交易日收盘价 → 计算收益 → 按RSI/量比/评分分组统计。

```python
# 腾讯API拉收盘价（批量）
import urllib.request
codes_str = ','.join(f"{'sh' if c.startswith(('6','5')) else 'sz'}{c}" for c in codes)
url = f'https://qt.gtimg.cn/q={codes_str}'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
resp = urllib.request.urlopen(req, timeout=15)
raw = resp.read().decode('gbk')
# 解析: fields = line.split('~')
#   [1]=名称 [2]=代码 [3]=现价/收盘 [4]=昨收 [33]=最高 [34]=最低
```

### ⚠️ 除权除息处理

推荐日到回测日期间可能有除权除息（如骏成科技6/1除权36.53→25.02）。
**必须用本地K线缓存验证**：如果推荐价与前一交易日收盘价差距>15%且无涨跌停，大概率是除权。
处理方式：用推荐日的**除权后价格**（即6/1当天的实际收盘价）作为基准，而非推荐时记录的价格。

```python
# 从K线缓存验证
with open(f'~/oddindicators/data/klines_cache/{code}.json') as f:
    d = json.load(f)
last3 = d['klines'][-3:]
# 如果最后一天的open远低于前一天的close → 除权
if last3[-1]['open'] < last3[-2]['close'] * 0.85:
    rec_price = last3[-1]['close']  # 用除权后收盘价
```

### 实证发现（6/1推荐→6/4收盘回测，3个交易日）

**量比反转规律（关键发现）**：
- 量比1.5-2.5（温和放量）：10只，均+4.92%，8/10涨 ← **最佳甜点区**
- 量比>2.5（暴量）：3只，均-3.66%，1/3涨 ← **暴量反而是出货信号！**
- 量比<1.5（缩量）：7只，均+3.08%，3/7涨

**⚠️ 这与V7.1扫描器的量比奖励逻辑矛盾**：V7.1给量比>1.8加分，但实证显示量比>2.5的票反而亏钱。
**建议**：在V7.1输出后加一层过滤——量比>2.5的标注⚠️暴量风险，或降级处理。

**RSI分组规律**：
- RSI<40（超卖）：3只，均+6.88%，2/3涨 ← 超卖反弹最强
- RSI40-60（中性）：16只，均+2.01%，9/16涨
- RSI>60：样本不足

### 超买惩罚公式（6/4回测发现+6/1再次验证）

上次回测发现评分最高的票（120分）全部亏钱（超买陷阱）。本次3日回测进一步确认：
- **5日涨幅>20% → 扣15分**
- **RSI>70 → 扣10分**
- **60日价位百分位>90% → 扣10分**

甜点区：RSI 40-60 + 5日涨<15% + 量比1.5-2.5 → 弱势反弹/震荡偏多股爆发力最强

### 板块集中度注意

6/1推荐→6/4回测中，TOP4全是光纤通信（亨通+26.91%/锐科+16.83%/永鼎+13.55%/长飞+13.18%）。
说明V7.1★★★信号在同一板块集中出现时，往往是板块行情而非个股alpha。
**回测时需标注板块归属**，避免把板块beta误判为选股alpha。

### V8.2 近一月回测实证（5/7~6/5，22交易日，88笔）— ⚠️ 已被V8.3取代，保留为历史参考

完整回测结果：53%胜率，均+0.59%，最佳单笔+12.36%，最差-7.60%

**⚠️ 评分悖论（重要发现）**：
- 评分80-89：70%胜率 +3.09%（10只）← **表现最佳**
- 评分100+：56%胜率 +1.18%（16只）
- 评分90-99：50%胜率 +0.04%（62只）← 最大群体但最平庸

结论：90+高分股可能已经"过热"，80-89的"次高"才是甜蜜区。未来调参应考虑对90-99区间额外审查。

**量比区间月度验证**（22天稳定模式）：
- 量比2.0-2.5：59%胜率 +0.88%（27只）
- 量比1.0-1.5：54%胜率 +1.05%（37只，最大样本）
- 量比1.5-2.0：**41%胜率 -0.98%**（22只）← **最差区间，月度稳定翻车**
- 量比>2.5：样本仅2只不具代表性

**盘中获利空间（止盈策略依据）**：
- 盘中最大涨幅：均+3.98% 中位+2.96%
- 盘中最大跌幅：均-3.02% 中位-2.56%
- 收盘收益：均+0.59% ← 利润回吐严重
- 盘中触+2%：67%（59/88）← **+2%止盈执行率很高**
- 盘中触+3%：49%
- 盘中触+5%：31%
- 盘中触-3%：44% ← 约一半会盘中跌破-3%

**周度波动**：最差周35%/-1.00%，最佳周65%/+0.61%。单日全军覆没可能（5/27：0%/-4.08%）。

**反复出现的地雷股**：美联新材(-7.6%/-4.4%)、新朋股份(-7.0%)、博力威(-6.0%)——连续多日推荐连续亏损，需加"近期推荐失败排除"机制。

## V8.3 完整交易策略（回测验证）

### 核心原则
**宁可空仓不可乱买** — 大盘空头（收盘同时在MA5和MA10下方）时直接空仓，不选股不推荐。

### 五重过滤体系

| 层级 | 过滤条件 | 回测依据 |
|------|----------|----------|
| 第零重 | 大盘MA5+MA10双线空头→空仓 | 5/25~6/5无过滤-11.47%，MA10过滤0%全程空仓 |
| 第一重 | 波动率≥5% | 高波动区才有超额收益 |
| 第二重 | 量比<1.0硬过滤 | 38%胜率/-0.74%，缩量=毒药 |
| 第三重 | 超买过滤(5日涨>15%或RSI>70) | 过热股次日大跌概率高 |
| 第四重 | 评分80-89甜点区 | 70%胜率+3.09%，90+反而过热 |

### V8.3 参数

```python
MARKET_MA_SHORT = 5; MARKET_MA_LONG = 10  # 双线空头→空仓
SCORE_MIN = 80; SCORE_MAX = 89            # 甜点区
TOP_N_OUTPUT = 1; MAX_POSITIONS = 1       # 满仓1只
STOP_LOSS_PCT = -0.12; TAKE_PROFIT_TRIGGER = 0.04; TRAILING_STOP_PCT = 0.01
```

### V8.3 回测
2026-01~06: 15笔/86.7%胜率/+88.83%。6月0交易（大盘空头正确空仓）。

## V9.0 主力跟庄增强版（2026-06-10）

### 核心改进（vs V8.3）
1. 大盘过滤从双线(MA5+MA10)改为**MA10单线** — 空头时也可操作
2. 新增**资金面因子**：量价背离/恐慌反转/悄然吸筹（基于K线量价代理指标）
3. 空头市场+资金面信号达标 → 允许开仓（V8.3一刀切空仓）
4. 评分区间放宽到**80-99**（V8.3是80-89）

### V9.1 参数（2026-06-10 T490回测冠军）

```python
MARKET_MA_LONG = 10       # MA10单线（不看MA5）
SCORE_MIN = 75; SCORE_MAX = 99  # 回测冠军放宽到75
FUND_FACTOR_ENABLE = True
FUND_FACTOR_WEIGHT = 30   # 资金面加分权重
FUND_MIN_STRENGTH_BEAR = 0.5  # 空头时最低资金面信号强度
STOP_LOSS_PCT = -0.08; TAKE_PROFIT_TRIGGER = 0.04; TRAILING_STOP_PCT = 0.02
POSITION_RATIO = 0.25     # quarter仓位（回测：仓位比例影响小，选股质量才是关键）
```

### ⚔️ 止盈止损回测冠军（6/14 88笔×840组合暴力搜索）

**旧V9.1参数已被淘汰！新冠军参数：**

```python
STOP_LOSS_PCT = -0.08      # 止损-8%（不变）
TAKE_PROFIT_TRIGGER = 0.03  # 激活+3%（旧+4%）
TRAILING_STOP_PCT = 0.005   # 回落0.5%（旧2%）← 最关键改动
MAX_HOLD_DAYS = 10          # 持有10天（旧20天）
```

回测结果：88笔/80.7%胜率/+300.5%/PF 3.58
旧V9.1(+4%激活回落2%)：+140% → 冠军比旧版翻倍

**回落越紧赚越多**（隆扬9笔验证）：0.5%→均+9.39% > 1%→+8.89% > 2%→+7.89%
**-8%止损在高波动股(日均振幅>8%)被扫概率仅5%，-3%被扫概率46.7%**

### detect_fund_signal() 三种信号

| 信号 | 条件 | 强度公式 |
|------|------|----------|
| 量价背离 vp_diverge | VR≥1.8 且 5日涨≤5% | min(VR/3, 1.0)，5日跌>3%则×1.5 |
| 恐慌反转 panic_reversal | 10日跌<-8% 且 日涨>2% 且 VR>1.5 | min(|g10d|/0.15,1) × min(VR/3,1) |
| 悄然吸筹 quiet_accum | 5日均VR<0.8 且 |5日涨|<3% | 固定0.3 |

### V9.1 回测（2026-06-10 T490，106.5分钟暴力搜索）
2026-01至今：25笔/72%胜率/+140.40%/空头15笔/80%胜率/PF3.4
V8.3同期对比：+38.57%/6笔/100%胜率
V9.1比V8.3提升+101.83%

### 跑V9.0
```bash
cd ~/oddindicators && env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 scripts/buy_scanner_v9.py full
```

## 资金流历史数据拉取（3/5/10/20日净流入）

东财 push2his 接口，拉取个股20日主力资金流向日K：

```python
import requests
session = requests.Session()
session.trust_env = True  # 走系统代理(clash 7890)，直连不通
headers = {'Referer': 'https://quote.eastmoney.com/', 'User-Agent': 'Mozilla/5.0'}

secid = f'0.{code}' if code.startswith(('0','3')) else f'1.{code}'
url = 'http://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get'
params = {
    'secid': secid,
    'fields1': 'f1,f2,f3,f7',
    'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65',
    'lmt': '20', 'klt': '101',
}
r = session.get(url, params=params, timeout=10, headers=headers)
flows = r.json()['data']['klines']
# 每行: "日期,主力净流入,小单净流入,..."
# ⚠️ 单位是元（不是万元！）需要 /10000 转万 或 /100000000 转亿
net_flows = [float(line.split(',')[1]) for line in flows]
net_3d = sum(net_flows[-3:])   # 3日累计
net_20d = sum(net_flows[-20:]) # 20日累计
```

**⚠️ 代理路由规则**：
- 东财 `push2his.eastmoney.com` 直连超时（被clash规则拦截）
- `env -u` 清代理也无效（系统级代理仍生效）
- **必须用 `session.trust_env = True` 走系统代理(7890)** 或显式 `proxies={'http':'http://127.0.0.1:7890'}`
- datacenter-web(`datacenter-web.eastmoney.com`) 同理需走代理
- 部分股票偶尔返回空（网络波动），重试即可

## V8.3 完整交易策略（回测验证）

| 层级 | 过滤条件 | 回测依据 |
|------|----------|----------|
| 第零重 | 大盘MA5+MA10双线空头→空仓 | 5/25~6/5无过滤-11.47%，MA10过滤0%全程空仓 |
| 第一重 | 波动率≥5% | 高波动区才有超额收益 |
| 第二重 | 量比<1.0硬过滤 | 38%胜率/-0.74%，缩量=毒药 |
| 第三重 | 超买过滤(5日涨>15%或RSI>70) | 过热股次日大跌概率高 |
| 第四重 | 评分80-89甜点区 | 70%胜率+3.09%，90+反而过热 |

### 交易纪律

```
买入: 次日开盘价，评分80-89分的TOP 1（高波动中小盘）
仓位: 满仓买入1只（100%资金）
止盈: +4%激活追踪，从最高点回落1%卖出
止损: -12%立即清仓
限制: 最多1只持仓 / 每天最多买1只 / 最长持20天
```

### 回测实证

**今年至今回测（2026-01-05 ~ 2026-06-05，100个交易日，三节点验证一致）**：

```
初始资金: ¥500,000 → 最终: ¥944,154 (+88.83%)
总交易: 15笔 | 胜: 13 负: 2 | 胜率: 86.7%
平均持仓: 4.1天
止盈13笔均+8.71% | 止损2笔均-12.00%
```

月度：01月4笔100%+¥250,320 | 02月1笔100%+¥27,599 | 03月2笔100%+¥43,331 | 04月6笔83%+¥94,216 | 05月2笔50%+¥28,688
最大单笔：联特科技+25.00%（满仓¥123,914）
6月0交易（大盘双线空头→V8.3-FINAL正确空仓）

**近一月T+1真实模拟**（5/7~6/5，50万/2仓/每天1只）：
- 13笔/月，77%胜率，均+0.53%，账户+2.72%
- 只有8天能买入，12天因仓位占资金被迫跳过

**评分区间表现**：
- 80-89分: 70%胜率 +3.09% ← 甜蜜区
- 90-99分: 50%胜率 +0.04% ← 最大群体但最平庸
- 100分: 56%胜率 +1.18% ← 过热，买评分100的-20.69%！

**量比区间表现**：
- 2.0-2.5: 59%胜率 +0.88%（加分+10）
- 1.0-1.5: 54%胜率 +1.05%（最大样本）
- 1.5-2.0: 41%胜率 -0.98%（最差区间）
- <1.0: 38%胜率 -0.74%（硬过滤）

**大盘趋势过滤对比**（近一月5/7~6/4）：
- 无过滤: 8笔38% -21.52%
- MA5过滤: 7笔43% -12.63%
- MA10过滤: 4笔25% -13.91%（但5/25~6/5全程空仓零亏损）

### buy_scanner.py V8.3 参数清单

> 参数进化方法论详见 `references/v83-evolution-methodology.md`（V8.2→V8.3-FINAL的6阶段数据驱动进化路径、三节点并行回测方法论、回测明细、脚本位置）

```python
# 大盘过滤
MARKET_FILTER_ENABLE = True
MARKET_MA_SHORT = 5        # 大盘MA5
MARKET_MA_LONG = 10       # 大盘MA10

# 超买过滤
OVERBOUGHT_5D_GAIN = 0.15  # 5日涨幅>15%排除
OVERBOUGHT_RSI = 70        # RSI>70排除

# 选股
SCORE_MIN = 80             # 最低评分
SCORE_MAX = 89             # 最高评分（90+过热排除）
TOP_N_OUTPUT = 1           # 只推荐1只
MAX_POSITIONS = 1          # 最大持仓1只
POSITION_RATIO = 1.0       # 满仓

# 候选池：仅高波动中小盘（不再包含中波动）

# 止盈止损
STOP_LOSS_PCT = -0.12      # 止损-12%
TAKE_PROFIT_TRIGGER = 0.04 # 止盈激活+4%
TRAILING_STOP_PCT = 0.01   # 回落1%卖出
MAX_HOLD_DAYS = 20         # 最长持仓天数
```

## 条件单参数换算（实盘止盈设置）

回测冠军参数（回落0.5%）是百分比，实盘券商条件单可能只支持绝对金额。换算时必须考虑股价级别：

### ⚠️ 高价股（>80元）条件单陷阱
- 回测冠军：回落0.5%（百分比）
- 130元股票 × 0.5% = 0.65元回落
- 高价高波动股日均振幅8-15%，130元日均波动10-15元
- **0.65元回落 = 日内波动的5% → 95%概率当天被洗出**

### 换算建议
| 股价级别 | 日均振幅 | 建议回落 | 回落百分比 |
|----------|----------|----------|-----------|
| <30元 | 3-5% | 0.5元 | ~2-3% |
| 30-80元 | 5-10% | 1-2元 | ~2-3% |
| 80-150元 | 8-15% | 3-5元 | ~2-4% |
| >150元 | 10-20% | 5-10元 | ~3-5% |

**核心原则**：回落绝对值必须 > 日均振幅的50%，否则只是"到价即卖"。
- 如果本意就是到价卖出 → 直接设限价单，不用条件单
- 如果本意是吃主升浪 → 回落至少2-4%

### 实盘案例（隆扬301389）
用户原设：激活125 + 回落0.5元 → 0.5元/125 = 0.4%，盘中必然秒触发
修正为：激活125 + 回落3元 → 3元/125 = 2.3%，给主力拉升留空间

### 分批条件单方案（轻仓适用）
- 第一批：≥120激活，回落2元，卖半仓
- 第二批：≥130激活，回落5元，卖剩余

## 关联技能

- **`top-trader-strategy`** — 独立于本skill的游资短线策略（上影线/一进二/抗跌模式），与本skill的V7.1+盘感长线逻辑互补。两个技能可以并行跑，候选池交叉验证。
- **`aidc-stock-trading`** — AIDC产业链专项策略（急跌反转/V反转/深度恐慌），如果候选股属于AIDC板块八子链，可调用此技能获取分板块最优参数。
- **`etf-volatility-rotation`** — ETF波动率轮动策略，独立于个股选股，用于大资金底仓管理。
- **`cyq-concentration-screener`** — 筹码集中度筛选，可作为本skill的辅助过滤层。
- **`bnf-panic-bottom`** — BNF恐慌抄底策略，与V9.1追涨互补的双通道系统（576参数暴力搜索验证，77%胜率+15%/PF7.9）。详见子技能。
- **`a-stock-analysis-playbooks`（通道② 地缘映射）** — 地缘政治事件分析与交易映射（新闻核实链+油金定价验证+情景树+A股板块映射）。用户丢来"XX国冲突/同盟/局势，帮分析一下"时路由到该技能的通道②；其 Step 5 纪律叠加（大盘裁判+季节窗口）反过来引用本 skill。
