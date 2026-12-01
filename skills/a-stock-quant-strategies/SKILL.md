---
name: a-stock-quant-strategies
display_name: A股量化策略全流程
display_name_en: A-Stock Quant Strategies
description: A股量化交易策略全流程：筹码集中度筛选（主力吸筹信号）、产业链量化分析（分板块差异化参数）、 持仓卖出纪律监控（V7.1动态止损+移动止盈）。覆盖从选股到卖出的完整量化工作流。 V7.1已部署(5/27)：SL5/8/12 + TP12% + TS6+6% → +28,333%（胜率64.9%）
description_zh: A股量化交易策略全流程：筹码集中度筛选（主力吸筹信号）、产业链量化分析（分板块差异化参数）、持仓卖出纪律监控（V7.1动态止损+移动止盈），覆盖从选股到卖出的完整量化工作流。
description_en: Full A-share quant workflow - chip-concentration screening (main-force accumulation signals), industry-chain quantitative analysis with per-sector parameters, and position-exit discipline monitoring (V7.1 dynamic stops plus trailing take-profit).
version: 1.0.0
metadata:
  trigger: 筹码集中度, CYQ筛选, 集中度筛选, 产业链分析, 上下游分析, 卖出监控, 持仓监控, 该卖吗, 止盈, 止损, 产业链量化, AIDC, 绿电, 行业链, 供应链量化, 主力吸筹, 筹码收敛, 筹码分布, 是你卖的, 谁卖的, 模拟盘, simulation
  created: 2026-06-02
---

# A股量化交易策略全流程

三个互补的量化策略模块，覆盖选股→分析→卖出全流程：
1. **筹码集中度筛选** — 盘后筛选主力吸筹信号
2. **产业链量化分析** — 分板块差异化策略参数
3. **卖出纪律监控** — V7.1动态止损+移动止盈执行

---

## §1: 筹码集中度筛选（主力吸筹信号）

### 核心逻辑
天通股份模式：70%筹码集中度从6.99%骤降到5.28%（问财真实值） → 次日涨停。
**筹码集中度骤降 + 放量上涨 = 主力吸筹后即将拉升。**

### 数据源优先级

**1️⃣ 问财真实数据（必须优先）** — 通过 thsdk 获取：
```python
import thsdk, os
ths = thsdk.THS({
    'username': os.environ['THS_USERNAME'],
    'password': os.environ['THS_PASSWORD'],
    'mac': os.environ.get('THS_MAC', '66:5f:74:1f:9d:5e')
})
ths.connect()
result = ths.wencai_nlp(query)
# result.data → list[dict]，key格式：集中度70[YYYYMMDD]（前缀匹配）
# 股票代码带 .SZ/.SH 后缀需strip
```

**2️⃣ 自算高斯核CYQ（辅助，仅趋势参考）** — 失真率67%，只能判断趋势方向，不能用于绝对阈值筛选。
脚本：`~/oddindicators/scripts/cyq_screener.py`

### 三种筛选模式

| 模式 | 问财查询模板 | 特点 |
|------|-------------|------|
| A: 天通模式（突发收敛） | 昨日70%集中度>5% → 今日<5%，放量上涨 | 捕捉单日骤降爆发信号 |
| B: 持续收敛（5日趋势） | 5日前70%集中度>8% → 今日<6%，放量上涨 | 温和收敛 |
| C: 绝对低位+KDJ金叉 | 70%集中度<5% + KDJ金叉 + 成交额>1亿 | 宽范围初筛 |

完整查询模板见 `references/cyq-wencai-queries.md`

### ⚠️ 关键陷阱
- **自算CYQ绝对值不可信**：自算3.58% vs 问财14.0%（4倍偏差），只看趋势方向
- **问财web接口已封**，唯一通道是 `thsdk.wencai_nlp()`
- **thsdk盘后可用**（16:00+），连接失败重试1-2次
- **限频**：问财接口 250ms/次，批量查询 `time.sleep(1)` 间隔
- **查询条件不要太严**："近20日最低" 仅筛出4只电力股，推荐用相对变化条件

### 与选股流程的关系
1. 盘后问财跑三种模式 → 次日关注池
2. 与V7.1★★★候选求交集，筹码收敛的优先
3. 对持仓票问财查询集中度变化，骤降=可能有动作

---

## §2: 产业链量化分析（分板块差异化参数）

### 适用场景
分析某个产业链（AIDC、新能源、医药、半导体等）的量化交易策略，区分上下游差异化参数。

### 工作流（5步）

**Step 1: 产业链分类** — 使用 `sector_mapping.json` 映射
```python
data_root = Path.home() / "oddindicators" / "data"
# sectors: 行业名 → {stocks: [...]}
# stock_sectors: 股票代码 → [行业1, 行业2]
# 自定义 chain_map: {'上游-芯片': ['AI算力','半导体'], ...}
```

**Step 2: 各子链波动特征画像** — 日波幅、ATR%、大阳/大阴率、连涨连跌概率
- 已知规律：上游芯片波动最大(日波2.52%)，配套绿电最稳(日波2.14%)

**Step 3: 跨链条领先/滞后分析** — cross-correlation with lag(-5~+5)
- 已知结论：AIDC全产业链高度同步(r>0.7)，无显著领先滞后
- ⚠️ 日度数据几乎总是同步最优(lag=0)，必须拉到周度/月度

**Step 4: 分子链网格搜索最优参数**
- 排序标准：夏普比率 > 均收益 > 胜率
- 已知发现：上游→V反转紧止损(1xATR)；中游→恐慌抄底宽止损(3xATR)；配套→恐慌抄底中止损(1.5xATR)

**Step 5: 输出策略文档** — 分类表+相关性矩阵+参数速查表+仓位建议

### 回测代码模板

趋势判断：
```python
def get_trend(closes, i):
    m5, m10, m20, m60 = calc_ma(closes,5,i), calc_ma(closes,10,i), calc_ma(closes,20,i), calc_ma(closes,60,i)
    if None in (m5,m10,m20,m60): return None
    if m5 > m10 > m20 > m60: return 'up'
    if m5 < m10 < m20 < m60: return 'down'
    return 'sideways'
```

ATR止损止盈：
```python
def backtest_trade(closes, i, sl_price, tp_price, max_hold=10):
    price = closes[i]
    if price <= 0: return None, None  # 必须防除零
    for j in range(1, max_hold+1):
        if i+j >= len(closes): break
        if closes[i+j] <= sl_price: return (sl_price-price)/price, j
        if closes[i+j] >= tp_price: return (tp_price-price)/price, j
    end = min(i+max_hold, len(closes)-1)
    return (closes[end]-price)/price, max_hold
```

### ⚠️ 陷阱
1. `price <= 0` 防除零 — 停牌/异常数据中 close 可能为 0 或负数
2. `stock_volatility_tiers.json` — low/mid/high_volatility 是 dict 不是 list
3. `sector_mapping.json` 两层映射 — 一只股票可属于多行业
4. 周度聚合必须用 ISO week
5. 日度相关性几乎总是同步最优(lag=0)，不要误读
6. 网格搜索参数可能过拟合，实盘留20%安全边际

详见 `references/industry-chain-aidc-results.md` — AIDC全产业链回测详细数据

---

## §3: 卖出纪律监控（V7.1部署）

### 分工
- **用户**：选股+买入（盘感决策）
- **AI**：监控持仓，触发卖出条件时提醒

### 卖出铁律（V7.1 ✅ 2026-05-27部署）
2750只中高波动股回测最优（V7.1胜过所有V8变体）：

1. **差异化止损** — 基于20日平均振幅自动分级：
   - 🟢 低波动(<3%) → SL=5%
   - 🟡 中波动(3-5%) → SL=8%
   - 🔴 高波动(>5%) → SL=12%
2. **移动止盈（6%启动+6%回撤）** — 更早启动锁利
3. **固定止盈12%** — 到位就走
4. **破MA20** — 收盘价跌破20日均线

### V8→V7.1回滚原因
V8移动止盈4-6%回撤截断70%+肥尾利润。核心洞察：A股中高波动盈利分布是肥尾的——22%交易能跑赢>10%。宽止损+高止盈+晚触发移动止盈是最优解。

| 参数 | V7.1 ✅ | V8保守 |
|------|---------|--------|
| 止损(高/中/低) | 12%/8%/5% | 11%/7%/5% |
| 固定止盈 | 12% | 25% |
| 移动止盈 | 6%+6% | 10%+6% |
| 总收益 | **+28,333%** | +13,712% |
| 胜率 | **64.9%** | 58.5% |

### 风口板块例外
AI算力/绿色电力/AIDC建设等趋势性板块用极宽止损(SL10/15/20%)，紧回撤(5%)。

判断依据：`data/wind_sectors.json`

### 数据源
- 持仓数据：`data/portfolio.json`（字段：`positions`不是`holdings`）
- 实时价格：`astock.tencent_quote(code)` — 返回`{code: {price, name, ...}}`
- K线/MA20：`astock.kline(code, 'daily', 30)` — 注意字段是`vol`不是`volume`

### 执行
- 自动(Cron)：`*/15 9-14 * * 1-5` sell_monitor.py
- 手动：`cd ~/oddindicators && python3 scripts/sell_monitor.py`

详见 `references/sell-v71-backtest-evidence.md` 和 `references/sell-dynamic-sl-backtest.md`

### 多模型量化评估联动
结合 `quant-volatility-trading` 五模型评估系统（GARCH/HMM/Kelly/PCA/量价）：
- HMM判定弱势 + Kelly>0 → 矛盾，触发额外关注
- PCA连续3日🔴(<-1.5) → 考虑提前离场
- 量化评分<35 → 建议减仓或清仓
- ⚡蓄力信号：HMM强势+PCA偏空 → 不扣分，高亮推送
- HMM强势是预测力最强单一信号
- Kelly=0可作过滤条件
- 输出用ASCII表格（┌──┬──┐格式）

### ⚠️ 坑点
- `portfolio.json`字段：`positions`（不是`holdings`），`cost`（不是`buy_price`）
- `astock.kline`参数：`'daily'`不是`'day'`，返回字段`vol`不是`volume`
- 移动止盈峰值：用K线历史high取最高值（买入日之后），不只用实时价
- 非交易时间：mootdx/腾讯返回上一交易日收盘价
- **股票代码核对**：分析前必须确认代码和名称匹配

### 脚本
`scripts/sell_monitor.py` — 完整持仓卖出监控脚本
`templates/sell-comprehensive_analysis.py` — 综合分析模板

---

## §4: 交易归属查证（实盘 vs 模拟盘）

用户问"X是你这边卖出的么/谁卖的"时，先分清三层：**真实券商账户**（portfolio.json/position.json，只读、AI 无下单通道）、**Hermes AI 模拟盘**（V9.1冠军引擎，跑在 VPS，看板 o.secscan.vip/simulation）、**外部妙想模拟盘**（mx-moni）。

查证顺序：实盘持仓文件 → 模拟盘看板（JS 渲染，navigate 后必须再 snapshot）→ 信号记录 grep。答复必须明确区分实盘与模拟盘，并给出触发规则。

详见 `references/real-vs-simulation-attribution.md` — 三层体系对照表、V9.1 模拟引擎参数（10:30/14:45 触发、+3% 激活回落 0.5% 止盈）、VPS 架构与坑点

---

## 关联技能
- `quant-volatility-trading` — V7.1核心策略+五模型量化增强
- `stock-screening` — 盘前选股全流程
- `strategy-evolution` — 策略体系进化
- `retail-flee-institutional-buy` — 盘感买入筛选
- `realtime-position-adjust` — 实盘调仓实时数据采集
- `thsdk` / `a-stock-data` — 数据获取工具
