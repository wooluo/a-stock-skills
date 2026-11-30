# A股事件拆解 API 速查（2026-08-26 实测）

## §1 实时行情双源

### 新浪（需 Referer，GBK）
```bash
curl -s -m 8 -H "Referer: https://finance.sina.com.cn" \
  "https://hq.sinajs.cn/list=sz002555,sh000001,sz399006" | iconv -f gbk -t utf8
# 字段序：名称,今开,昨收,现价,最高,最低,买一,卖一,成交量(股),成交额(元),...,日期,时间
```

### 腾讯（一次拉多只，GBK）
```bash
curl -s -m 8 "https://qt.gtimg.cn/q=sz002555,sz002602,sz002517,sh000001" | iconv -f gbk -t utf8
# v_ 变量 ~ 分隔字段：[3]现价 [4]昨收 [5]今开 [6]成交量(手)
# 涨跌/涨跌% 在 [31][32] 附近，[33]最高 [34]最低 [36]量额 [39]PE(TTM)
```
双源现价/最低/昨收一致才算验证通过（用户铁律：数据先验证再分析）。

## §2 公告列表（东财，盘中最快）

```bash
curl -s -m 10 "https://np-anotice-stock.eastmoney.com/api/security/ann?sr=-1&page_size=20&page_index=1&ann_type=A&client_source=web&stock_list=002555" \
  -H "User-Agent: Mozilla/5.0" -H "Referer: https://data.eastmoney.com/"
```
- 返回 `data.list[]`：`title` / `notice_date` / **`art_code`**（下载 PDF 用）
- ⚠️ `notice_date` 是字符串 `"2026-08-26 00:00:00"`，**不是毫秒时间戳**——`ts/1000` 会 TypeError
- ⚠️ 巨潮 cninfo `topSearch/detailOfQuery` 会**静默返回空 orgId**，后续 hisAnnouncement 查询退化为全市场公告噪音（看起来"有结果"其实全是别家公告）——公告排查一律走东财这个接口

## §3 财报 PDF 直链规则

```
https://pdf.dfcfw.com/pdf/H2_{art_code}_1.pdf
# 例：art_code=AN202608250006748934 → H2_AN202608250006748934_1.pdf（1.5MB 全文）
```
- 提取文本：`pdftotext -layout x.pdf x.txt`（系统自带 /usr/bin/pdftotext；pymupdf/fitz 常未装，别依赖）
- 章节定位 grep 词：`主要会计数据和财务指标` / `非经常性损益项目及金额` / `三、主营业务分析`（该节有"同比变动+变动原因"双列表，归因措辞就在这里）

## §4 业绩快查（东财 datacenter）

```bash
curl -s -m 10 "https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_LICO_FN_CPD&columns=ALL&filter=(SECURITY_CODE%3D%22002555%22)&pageNumber=1&pageSize=8&sortColumns=REPORTDATE&sortTypes=-1" \
  -H "User-Agent: Mozilla/5.0" -H "Referer: https://data.eastmoney.com/"
```
字段：`REPORTDATE` / `TOTAL_OPERATE_INCOME` / `YSTZ`(营收同比%) / `PARENT_NETPROFIT` / `SJLTZ`(净利同比%) / `BASIC_EPS` / `WEIGHTAVG_ROE`
- ⚠️ **`DEDUCT_PARENT_NETPROFIT` 返回 0/None，扣非不可用** → 用 §5

## §5 扣非净利正确来源（emweb F10）

```bash
curl -s -m 10 "https://emweb.securities.eastmoney.com/PC_HSF10/NewFinanceAnalysis/ZYZBAjaxNew?type=0&code=SZ002555" \
  -H "User-Agent: Mozilla/5.0" -H "Referer: https://emweb.securities.eastmoney.com/"
# data[].KCFJCXSYJLR = 扣非归母净利；TOTALOPERATEREVE = 营收（可与 §4 交叉验证）
# PARENT_NETPROFIT 在此接口返回 None，归母净利用 §4——两个接口各取所长
```

## §6 分红序列

```bash
# reportName=RPT_SHAREBONUS_DET，字段 IMPL_PLAN_PROFILE(方案) / EX_DIVIDEND_DATE(除权日)
https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_SHAREBONUS_DET&columns=ALL&filter=(SECURITY_CODE%3D%22002555%22)&sortColumns=REPORT_DATE&sortTypes=-1&pageSize=4
```

## §7 K线（近期走势对照）

```
https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol=sz002555&scale=240&ma=no&datalen=10
```
（北交所 920xxx 必须 bj 前缀、上证指数显式 sh000001——详见 memory 中新浪 K 线坑条目）

## 已知失败接口（别浪费时间）

- 东财 `push2.eastmoney.com/api/qt/stock/fflow/kline/get` 资金流：盘中偶尔空返回（2026-08-26 实测失败）
- 巨潮 cninfo 全链路：见 §2 警告
