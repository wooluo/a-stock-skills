# A股分红数据获取 & DRIP回测参考

## 分红数据获取

### 问财 NLP（推荐，精确确认）

```bash
cd ~/oddindicators && bash -i -c 'env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 -c "
import thsdk, os, json, time
# A股分红数据获取 & DRIP回测参考

## 分红数据获取（三层来源）

### 来源1: 东财 RPT_LICO_FN_CPD（✅ 推荐，全量历史+精确值）

东财RPT_LICO_FN_CPD虽名"财务指标"，但 `ASSIGNDSCRPT` 字段包含完整的"10派X元"分红描述，覆盖所有历史财年，**是最可靠的完整历史分红数据源**。

```python
import requests, re
session = requests.Session()
session.trust_env = True
proxies = {'http': 'http://127.0.0.1:7890', 'https': 'http://127.0.0.1:7890'}
h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

url = 'https://datacenter-web.eastmoney.com/api/data/v1/get'
params = {
    'reportName': 'RPT_LICO_FN_CPD',
    'columns': 'SECURITY_CODE,SECURITY_NAME_ABBR,REPORTDATE,ASSIGNDSCRPT,ZXGXL',
    'filter': '(SECURITY_CODE="600036")',
    'pageSize': '100',
    'sortColumns': 'REPORTDATE',
    'sortTypes': '-1',
    'source': 'WEB', 'client': 'WEB',
}
r = session.get(url, params=params, timeout=15, headers=h, proxies=proxies)
d = r.json()
for item in d['result']['data']:
    desc = item.get('ASSIGNDSCRPT', '')
    if desc and desc != 'None' and '不分配' not in desc:
        m = re.search(r'10派([\d.]+)元', desc)
        div = float(m.group(1))/10 if m else 0
        # 送股: 10送X → bonus = X/10
        # 转增: 10转X → convert = X/10
        print(f"{item['REPORTDATE'][:10]}  每股派{div:.3f}元  {desc}")
```

**关键字段**：
- `REPORTDATE` — 财年截止日 (YYYY-MM-DD)
- `ASSIGNDSCRPT` — 分红描述，格式如 "10派20.00元(含税,扣税后18.00元)" / "10送3.00派1.00元" / "10转5.00派1.10元"
- `ZXGXL` — 股息率(当前价/年度分红)

**⚠️ 需走HTTP代理(127.0.0.1:7890)**，直连超时。

### 来源2: 问财 NLP（精确确认最近几年）

问财只返回最近几个财年的数据，适合验证东财数据精度：

```bash
cd ~/oddindicators && bash -i -c 'env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 -c "\nimport thsdk, os, json, time\nths = thsdk.THS({\\\"username\\\": os.environ[\\\"THS_USERNAME\\\"], \\\"password\\\": os.environ[\\\"THS_PASSWORD\\\"], \\\"mac\\\": os.environ.get(\\\"THS_MAC\\\", \\\"\\\")})\nths.connect(); time.sleep(0.5)\nr = ths.wencai_nlp(\\\"600036历年每股分红\\\")\ndata = r.data or []\nfor s in data:\n    print(json.dumps(s, ensure_ascii=False))\nths.disconnect()\n\"'
```

**返回字段格式**：`每股股利(税前)[YYYYMMDD]` 和 `除权除息日[YYYYMMDD]`
- `[YYYYMMDD]` 是**财年截止日**（如20231231=2023年报），不是除权日！
- 除权日需从 `除权除息日[YYYYMMDD]` 字段获取

### ⚠️ 年度偏移规则（极易出错！）

年报分红的除权日在**次年7月**，中报分红除权日在**次年1月**：

| 财年 | 分红类型 | 除权月份 | 示例 |
|------|---------|---------|------|
| 2024年报 | 年度分红 | 2025年7月 | 除权日2025-07-11 |
| 2025中报 | 特别分红 | 2026年1月 | 除权日2026-01-16 |
| 2025年报 | 年度分红 | 2026年7月 | 除权日2026-07-10 |

**坑点**：除权日年份 ≠ 财年年份，差1年。构建分红时间表时必须用除权日而非财年。

### 已废弃接口

| 接口 | 状态 |
|------|------|
| RPT_F10_EH_DIVIDEND | ❌ "报表配置不存在" |
| 腾讯bonus API (`web.ifzq.gtimg.cn/.../bonus/query`) | ❌ "No dispatch info found" |

## ⚠️⚠️⚠️ DRIP回测致命陷阱

### 陷阱1: 字符串日期比较格式不一致（2026-08-01踩坑）

**Bug**：`ALL_DIVIDENDS` 中除权日格式混用 `"2003-07"` (7位) 和 `"2024-07-11"` (10位)。
Python字符串比较 `"2017-06" >= "2016-08-01"` → True（看似正确），但 `"2016-08" >= "2016-08-01"` → **False**（因为7位短字符串被判定小于10位长字符串！）。

**后果**：同月除权日被错误跳过，或回测起始日之前的分红被错误触发（回测首日触发2002年至今所有历史分红，分红金额虚高数十倍）。

**修复**：所有除权日统一为 `YYYY-MM-DD` (10位)格式：
```python
ALL_DIVIDENDS = [
    ("2002-12-31", "2003-07-01", 0.120, 0, 0),   # ✅ 10位
    # ("2002-12-31", "2003-07", 0.120, 0, 0),     # ❌ 7位, 会出bug
]
```

### 陷阱2: 边界过滤缺 div_date >= start_date

**必须用 `div_date >= start_date`** 限制只处理回测期间内的分红。
否则回测开始第一天会触发所有历史分红（2002年至今），导致分红金额虚高数十倍。
验证方法：打印第一年的分红金额，如果超过初始资金×5%则大概率有bug。

### 陷阱3: K线未复权 vs 前复权

**本地K线缓存(`klines_cache/`)是未复权(未复权)数据！**

验证方法：看除权日前后价格是否有跳变：
- 招商银行 2024-07-11 除权(派1.972)：收盘从34.68跳到32.90（跌1.78≈分红×(1-10%税)）
- 如果是前复权，除权日前后价格应无跳变

**对DRIP回测的影响**：未复权K线 + 分红再投资 = 逻辑正确。除权日当天价格已经除权，分红按除权前持股数×每股派息计算，再按除权后价格买入——逻辑自洽。

### 陷阱4: 送转股(送股/转增)必须计入

东财 `ASSIGNDSCRPT` 可能包含送股或转增，会改变持股数量：
- "10送3.00派1.00元" → 每10股送3股+派1元
- "10转5.00派1.10元" → 每10股转增5股+派1.1元

**DRIP引擎必须同时处理送转股**：除权日持股数按比例增加，再计算派息。
```python
if bonus > 0:  # 送股
    total_shares += total_shares * bonus / 10
if convert > 0:  # 转增
    total_shares += total_shares * convert / 10
if cash > 0:  # 派息
    div = total_shares * cash  # 用送转后的持股数
    total_shares += (div * (1 - tax)) / price
```

## DRIP回测关键设计

### 分红再投资逻辑

```python
# 除权日触发分红 → 扣税(10%) → 按当日收盘价再买入
for fiscal, ex_date, cash, bonus, convert in ALL_DIVIDENDS:
    if ex_date >= start_date and date >= ex_date and total_shares > 0:
        # 1. 送转股先算（改变持股数）
        if bonus > 0:
            total_shares += total_shares * bonus / 10
        if convert > 0:
            total_shares += total_shares * convert / 10
        # 2. 派息再投资
        if cash > 0:
            div_gross = total_shares * cash
            div_tax = div_gross * TAX_RATE  # 持股>1年免税, 1月~1年10%, <1月20%
            div_net = div_gross - div_tax
            total_shares += div_net / price
```

### ETF K线（腾讯API）

本地缓存只有个股K线，ETF需实时拉取：

```python
url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix},day,{start},{end},200,'
# prefix格式: sh510300, sz159915 等
# 无需代理，直连即可
```

## 招商银行完整分红历史（东财精确+问财确认）

| 财年 | 除权日 | 每股派息(税前) | 送/转 | 来源 |
|------|--------|---------------|------|------|
| 2002 | 2003-07 | 0.120 | — | 东财 |
| 2003 | 2004-06 | 0.092 | 10转2 | 东财 |
| 2004 | 2005-06 | 0.110 | 10转5 | 东财 |
| 2005 | 2006-06 | 0.080 | — | 东财 |
| 2006 | 2007-06 | 0.120 | — | 东财 |
| 2007 | 2008-06 | 0.280 | — | 东财 |
| 2008 | 2009-06 | 0.100 | 10送3 | 东财 |
| 2009 | 2010-06 | 0.210 | — | 东财 |
| 2010 | 2011-06 | 0.290 | — | 东财 |
| 2011 | 2012-06 | 0.420 | — | 东财 |
| 2012 | 2013-06 | 0.630 | — | 东财 |
| 2013 | 2014-06 | 0.620 | — | 东财 |
| 2014 | 2015-06 | 0.670 | — | 东财 |
| 2015 | 2016-06 | 0.690 | — | 东财 |
| 2016 | 2017-06 | 0.740 | — | 东财 |
| 2017 | 2018-06 | 0.840 | — | 东财 |
| 2018 | 2019-06 | 0.940 | — | 东财 |
| 2019 | 2020-06 | 1.200 | — | 东财 |
| 2020 | 2021-07 | 1.253 | — | 东财 |
| 2021 | 2022-07 | 1.522 | — | 东财 |
| 2022 | 2023-07 | 1.738 | — | wencai |
| 2023 | 2024-07-11 | 1.972 | — | wencai确认 |
| 2024 | 2025-07-11 | 2.000 | — | wencai确认 |
| 2025中报 | 2026-01-16 | 1.013 | — | wencai确认 |
| 2025年报 | 2026-07-10 | 1.003 | — | wencai确认 |
