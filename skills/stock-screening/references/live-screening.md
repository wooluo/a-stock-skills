# 盘中实时选股（盘感选股）

盘中根据实时行情动态筛选可操作标的。与盘前V9.1扫描互补：V9.1用本地脚本跑历史K线，盘中选股用实时API拉当日数据+本地缓存评分。

## 触发词
「盘感选股」「现在选股」「筛选」「尾盘还能买什么」

## 第1步：大盘裁判（必做，每次）

```python
import urllib.request
url = 'https://hq.sinajs.cn/list=sh000001'
req = urllib.request.Request(url, headers={'Referer': 'https://finance.sina.com.cn'})
resp = urllib.request.urlopen(req, timeout=10)
# GBK编码，逗号分隔，parts[3]=现价
```

判定规则（V9.1）：现价 > MA10 → 可操作；否则空头不开仓。
判定规则（V3-CHAMPION）：现价需在4MA中≥3条上方。
**大盘空头时直接告知空仓，不选股。**

## 第2步：拉涨幅排行（新浪API，最稳定）

```python
import urllib.request, json

all_stocks = []
for page in range(1, 6):
    url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/'
           f'json_v2.php/Market_Center.getHQNodeData?page={page}&num=100'
           f'&sort=changepercent&asc=0&node=hs_a&symbol=&_s_r_a=sort')
    req = urllib.request.Request(url, headers={
        'Referer': 'https://finance.sina.com.cn',
        'User-Agent': 'Mozilla/5.0'
    })
    resp = urllib.request.urlopen(req, timeout=15)
    raw = resp.read().decode('gbk')
    data = json.loads(raw)
    all_stocks.extend(data)
```

### 字段说明（新浪HQNodeData）
- `code`: 6位代码
- `name`: 名称
- `trade`: 现价
- `changepercent`: 涨跌幅%
- `volume`: 成交量（手）
- `amount`: 成交额（元）
- `nmc`: 流通市值（**万元**！）
- `turnoverratio`: 换手率%
- `per`: 市盈率（⚠️ 字段名是 `per` 不是 `pe`；用 `pe` 键取值恒为0——2026-08-27实证全表PE=0，换 `per` 后修复）

### ⚠️ 排行API两个坑（2026-08-27实证）
1. **翻页重复**：page=0 与 page=1 返回重叠数据（光智科技300489单轮出现两次）。累加必须按 `code` 去重（`seen_codes` set，注意要在循环**前**初始化）。
2. **覆盖策略**：不固定5页——逐页拉、当页尾涨幅<1.8%即停（10页封顶），普涨日自动扩面（08-27实拉886只）。

**市值前1000白名单（用户铁律，盘中选股同样必须）**：另拉10页 `sort=mktcap` 构建top1000集合，初筛 `code not in top1000` 直接剔除（08-27实跑剔除202只）。

## 第3步：初筛过滤

```python
candidates = []
for s in all_stocks:
    chg = float(s['changepercent'])
    amt = float(s['amount'])
    nmc = float(s['nmc']) * 1e4  # 万元→元
    turnover = float(s['turnoverratio'])
    
    # 基本过滤
    if chg < 2 or chg > 9.5: continue      # 涨幅2-9.5%
    if amt < 1e8: continue                  # 成交额>1亿
    if nmc < 3e9 or nmc > 50e9: continue    # 流通市值30-500亿
    if turnover < 2 or turnover > 15: continue  # 换手率2-15%
    if s['code'].startswith(('8', '4')): continue  # 排除北交所
    if 'ST' in s['name'] or '退' in s['name']: continue
    
    candidates.append(s)
```

## 第4步：K线评分（先验缓存新鲜度！）

**⚠️ 缓存时效铁律（2026-08-27实证：本地缓存停在08-21，缺3个交易日）**：评分前先抽样检查缓存最后bar日期==最新交易日；陈旧则**整体弃用**，对每只候选用腾讯API现拉90日日K：
```python
url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,,,90,'
# key兼容：d.get('day') or d.get('qfqday')；盘中自带今日实时bar
# 若今日bar缺失：用新浪排行行的 open/high/low/volume 合成追加（量单位与腾讯日K一致按手处理）
```
陈旧数据算出的RSI/5日涨幅/量比全错——用户数据铁律零容忍。

对每只候选股取90日K线（缓存新鲜则用缓存，否则腾讯现拉）算技术指标：

### 评分体系（L1满分75）

| 指标 | 满分 | 标准 |
|------|------|------|
| 量比 | 25 | 1.5-2.5→25, 1.2-1.5或2.5-3.0→20, <1.2→5 |
| RSI(14) | 25 | 40-60→25, 60-70或30-40→20, >70或<30→10 |
| 5日涨幅 | 15 | <5%→15, 5-10%→12, 10-15%→8, >15%→3 |
| 趋势(MA排列) | 10 | price>MA5>MA10→10, price>MA5→7, 其他→3 |

### 输出分级
- **★★★ L1=75 甜点区**：量比1.5-2.5 + RSI40-60 + 5日涨<15%
- **🥈 L1=65-74 次优区**：有1-2项偏离甜点

### 量比计算（盘中必须做时间校正）
```python
# VR = (今日至今成交量 / 已交易分钟) / (前5完整日均量 / 240)
# A股时段 9:30-11:30 / 13:00-15:00，午休不计；570=9:30 690=11:30 780=13:00 900=15:00
t = now.hour * 60 + now.minute
if t < 570:    elapsed = 1
elif t <= 690: elapsed = t - 570                  # 早盘：必须线性 t-570
elif t < 780:  elapsed = 120                      # 午休封顶120
else:          elapsed = min(240, 120 + t - 780)  # 午后
vol_ratio = (today_vol / elapsed) / (avg5_vol / 240)
# ⚠️ 2026-08-27踩坑：把 9:30~13:00 一律当 elapsed=120（10:35实际只交易65分钟），
#    量比被低估约 120/65≈1.85 倍。早盘必须用 t-570 线性折算。
# ⚠️ 开盘30分钟竞价脉冲使量比虚高，10:00前仅作参考。
```

## 尾盘买入专用筛选（14:30后）

尾盘选股与常规选股差异：**涨幅不能太高**（追高风险），重点看PE和趋势。

### 尾盘评分调整
- 涨幅权重降低（0-5.5%给满分，>7%扣分）
- PE权重增加（PE<30加分，PE>200扣分）
- 新增20日趋势因子（20日涨幅>0给加分）

### 尾盘额外过滤
```python
if chg > 6: score -= 10   # 追高风险
if pe > 150: score -= 5   # 高估值风险
# 优先输出：涨幅3-5% + PE<50 + 量比1.5-2.5的票
```

## 输出格式

```
盘感选股 V9.1（日期 时段）
上证XXXX ✅
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

★★★ L1=75 甜点区

代码     名称      现价    涨幅  量比  RSI  5日   PE    额
──────────────────────────────────────────────
XXXXXX   XXXX      XX.XX  +X.X% X.Xx XX.X X.X%  XX    X.X亿

🥈 L1≥65 次优区
...

⚠️ 追高风险提示 + 明天缩量企稳再买的建议
```

## 注意事项

1. **新浪排行API** 每次拉100只，拉5页=500只覆盖涨幅前500名，足够覆盖2%+涨幅的票
2. `nmc` 字段单位是**万元**，过滤时必须 `*1e4` 转元
3. 新浪API偶尔返回空（网络波动），重试即可
4. 盘中跑多次结果变化大（价格/量比分钟级变动），尾盘跑最稳
5. **不要复用缓存数据**——每次重新拉实时行情
6. 多次跑同一时段排名变化不大=趋势确认；变化大=市场分歧
7. 季节风险窗口（如验真杀8/15-8/31）内，PE>150的领涨票优先标注规避——中报证伪地雷
8. 空头市场甜点区0只属正常；次优区数据仍值得记录，配合 recommendations_latest.json 交15:35回测cron跟踪
