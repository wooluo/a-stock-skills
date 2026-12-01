---
name: haotian-stock-picking
display_name: 昊天意志选股法
display_name_en: Haotian Policy Picking
description: 基于"昊天意志"（政策导向）的A股板块轮动选股框架。 核心逻辑：政策定方向→资金跟政策→股价3-4倍回撤帮企业融资→轮动到下一个。 触发词：「昊天」「昊天意志」「政策导向」「新质生产力」「板块轮动」「下一个板块」
description_zh: 基于「昊天意志」（政策导向）的A股板块轮动选股框架：政策定方向 → 资金跟政策 → 板块轮动。触发词 - 昊天/政策导向/新质生产力/板块轮动。
description_en: Policy-driven A-share sector-rotation framework (Haotian will) - policy sets direction, capital follows policy, sectors rotate in turn.
version: 1.0.0
---

# 昊天意志选股法

> 在A股，避免成为"家人"（被套散户），就得读懂"昊天意志"——政策导向。

## 核心框架

### Step 1: 识别昊天点名方向
- 关注国务院/工信部/发改委最新发布的产业政策文件
- "新质生产力"是总纲，具体细分赛道会轮动
- 已炒作过的不是下一个，要找刚被点名的

### Step 2: 政策→行业映射
- A股创业板+科创板 = 中国纳斯达克，核心诉求是**融资**
- 政策支持的企业会被拉到3-4倍后回撤，过程中通过定增/发债/股权质押帮企业融资
- 只有符合"新质生产力"的行业才会被政策青睐
- 传统行业（白酒、地产、传统医药）除非有重大创新项目，否则难有趋势性行情

### Step 3: 推导下一板块（轮动逻辑）
- 已完成轮动的赛道：AI算力→人形机器人→光纤/光模块→AIDC算力租赁→低空经济
- 推导方法：已炒作板块的**自然延伸** + **最新政策文件催化**

#### 政治局会议 = 昊天最高指令
- **每年4月/7月/10月/12月**的政治局会议是经济政策最高信号
- 政治局会议直接点名 > 部委文件 > 媒体报道
- 解码方法：把会议通稿中的每个"新提法"映射到具体板块
- 2026年4月28日政治局会议六大基建网：**水网、新型电网、算力网、新一代通信网、城市地下管网、物流网**
- 关键映射：
  - "新型电网" → 特高压、智能电网、电网设备
  - "算力网" → AIDC、算力租赁、光模块
  - "新一代通信网" → 卫星互联网、6G
  - "能源资源安全" → 稀土、矿产、战略资源
  - "产业链自主可控" → 半导体、稀土永磁
  - "人工智能+" → AI应用、智能驾驶
  - "适度宽松货币政策" → 利好成长股、金价

#### 章盟主持仓跟踪法
- 每季度末的一季报/中报/三季报/年报会披露前十大股东
- 章建平持仓是**顶级信号**：33亿=重仓确认、3亿=试探
- 叠加政策催化：如果章盟主持仓方向与政治局会议指向一致 → 最高确认
- 案例：2026Q1章盟主33亿重仓北方稀土 → 4/28政治局会议提"能源资源安全"+"自主可控" → 双重确认

### Step 4: 筛选龙头（章盟主式）
1. 用thsdk获取概念板块成分股（ths.wencai_nlp）
2. 获取实时行情（ths.market_data_cn），筛选市值>50亿
3. 计算量比（当日成交量/20日均量），筛选量比≥1.5（放量信号）
4. 筛选条件：
   - 市值50-300亿（弹性好）
   - 量比>1.5（有资金关注）
   - 当日涨幅>0（放量+涨=吸筹，放量+跌=出货）
   - **排除科创板688xxx**（用户无权限）

### Step 5: 操作节奏
1. **现在**：识别龙头，观察
2. **第一波拉升**：不追，记录龙头辨识度
3. **第一次回踩**：缩量不破启动位 → 半仓试探
4. **第二波放量破前高**：确认主升浪 → 加重仓
5. **止损**：跌破启动位无条件走人

## 昊天意志"资源牌"分类框架

### 🟢 进攻型（中国卡别人）— 优先选择
| 资源 | 中国份额 | 弹性 | 标的 |
|------|---------|------|------|
| 稀土 | 80%产量 | ⭐⭐⭐ | 北方稀土、中钨高新 |
| 六氟化钨(WF6) | 60-70%产能 | ⭐⭐⭐ | 中钨高新、东材科技 |
| 钨 | 80%产量 | ⭐⭐ | 厦门钨业、西部材料 |

核心逻辑：资源垄断→出口管制→涨价分羹→换技术/优先供应（同稀土剧本）
- WF6是半导体CVD不可替代的前驱气体
- 2026年受日本产能风险催化，价格大幅拉升
- 章盟主Q1调仓 = 从AI(防御/被动) → 资源(进攻/主动)：退出寒武纪→33亿重仓北方稀土→加仓东材科技→新进西部材料

### 🟡 防御型（别人卡中国）— 谨慎参与
| 资源 | 进口依赖 | 弹性 | 标的 |
|------|---------|------|------|
| 氨气/氦气 | 84-90% | ⭐ | 华特气体、蜀道装备 |
| 光刻胶 | >90% | ⭐ | 晶瑞电材 |

### 风电+特高压方向（算力中心80%绿电硬指标）
- 风电24小时发电 > 光伏仅白天 > 水电丰枯水波动
- 特高压是西北风电输送到东部的关键环节
- 算力中心扩产（内蒙/青海/宁夏）→ 风电确定性需求

## 关键原则
- 只做龙一，不做龙二龙三
- 放量+涨=关注，放量+跌=远离
- 不追涨停，等回踩
- 鱼头不吃，吃鱼身
- **优先选进攻型资源股**：涨价弹性大+出口管制政策催化+市场份额扩张

## thsdk正确用法（踩坑记录）
```python
import sys, os
sys.path.insert(0, os.environ.get('HOME', '') + '/.local/lib/python3.12/site-packages')

# 1. 设置环境变量（从bashrc读取）
bashrc = open(os.path.join(os.environ.get('HOME', '.'), '.bashrc')).read()
for line in bashrc.split('\n'):
    if 'THS_USER' in line or 'THS_PWD' in line:
        line = line.strip()
        if line.startswith('export '): line = line[7:]
        if '=' in line:
            key, val = line.split('=', 1)
            os.environ[key.strip()] = val.strip().strip('"').strip("'")

# 2. 正确import是 THS（大写），不是 ths
from thsdk import THS
ths = THS()

# 3. connect()连接，不是login()（自动从环境变量读凭证）
ths.connect()

# 4. 调用API，返回Response对象
data = ths.market_data_cn('USZA300596', '汇总')

# 5. Response对象用 .to_dict() 获取数据，不是 .iterrows()
#    .df 需要pandas且可能报错，.to_dict() 更稳定
#    .success 判断是否成功, .error 看错误信息
if data.success:
    result = data.to_dict()  # 返回dict
else:
    print(data.error)

# 6. 概念搜索
bc = ths.wencai_nlp('脑机接口概念')
if bc.success:
    stocks = bc.to_dict()

# 7. 用完断开
ths.disconnect()
```

### K线查询（额外坑）
```python
from datetime import datetime, timezone, timedelta
tz = timezone(timedelta(hours=8))
# 必须传datetime对象（带tzinfo），不能传字符串！
# 必须同时提供 start_time 和 end_time！
klines = ths.klines('USHA600111',
    start_time=datetime(2026,3,1,tzinfo=tz),
    end_time=datetime(2026,4,29,tzinfo=tz),
    interval='day')
if klines.success:
    for bar in klines.to_dict()['data'][-10:]:
        print(f"{bar['时间']} 收{bar['收盘价']} 量{bar['成交量']}")
```

### 股票/概念搜索
```python
ths.search_symbols('豪威集团')  # 搜索股票，返回Code/Name/THSCODE
ths.ths_concept('USHA600111')   # 查股票所属概念
```

**重要提示：**
- 不要用heredoc/内联python执行，shell转义会出问题。**写.py文件再执行**
- thsdk代码格式：USHA+6位(沪A)、USZA+6位(深A)
- 用户无科创板(688xxx)权限，筛选时必须排除
- `.df`属性依赖pandas，如果pandas坏了就用`.to_dict()`
- **非交易时间**：价格字段返回2147483648(INT_MAX)，用`昨收价`字段代替
- **T+1规则**：今天买入的股票availCount=0，明天才能卖
- **API频率限制**：两次调用间隔至少3秒，否则报code 112
