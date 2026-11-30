# marketdata-verification-recipes · 行情数据核验配方

> 来源：600498 烽火通信 2026-08-27 深度分析实战。与 `eastmoney-api-quirks.md` 配套使用。

## §1 腾讯快照字段表 + 52 周高低点核验法

`https://qt.gtimg.cn/q=sh600498`（GBK；按 `~` 分割后）：

| 下标 | 字段 | 下标 | 字段 |
|---|---|---|---|
| f[3] | 现价 | f[38] | 换手率% |
| f[4] | 昨收 | f[39] | 量比 |
| f[5] | 今开 | f[43]? | — |
| f[33] | 成交量(手) | f[44] | 流通市值(亿) |
| f[44..] | ... | f[45] | 总市值(亿) |
| f[46] | PB | f[47..] | 涨停/跌停价 |

**52 周高低点字段不可信**：600498 实例中腾讯快照字段返回 43.53/35.61，而前复权
K 线实际区间 84.59/32.05（快照字段疑似只覆盖近段窗口）。技术结论前必须核验：

```python
# 新浪前复权日K（120-240根），直连可靠
url = ("https://finance.sina.com.cn/realstock/company/sh600498/hisdata/klc_kl.js"
       # 或 /quotes_service/api/json_v2.php/CN_MarketData.getKLineData?
       # symbol=sh600498&scale=240&ma=no&datalen=120  （scale=240=日线）
```

判定规则：距高/距低/MA60/MA120/Stage 全部用前复权序列算；快照字段只作参考。
未复权 K 线遇除权 → 长均线（MA60+）全面失真，双周期数据对不上时先怀疑除权。

## §2 东财搜索 API（新闻/舆情归因，可靠源）

比新浪滚动 API 可靠（无陈年缓存问题）；一次返回标题/摘要/时间/**落地页 URL**
（可直接作为分析报告的 evidence 引用）。

```python
import urllib.request, urllib.parse, json

def em_search(kw, size=5):
    param = {"uid": "", "keyword": kw, "type": ["cmsArticleWebOld"],
             "client": "web", "clientType": "web", "clientVersion": "curr",
             "param": {"cmsArticleWebOld": {"searchScope": "default",
             "sort": "time", "pageIndex": 1, "pageSize": size,
             "preTag": "", "postTag": ""}}}
    url = ("https://search-api-web.eastmoney.com/search/jsonp?cb=cb&param="
           + urllib.parse.quote(json.dumps(param, ensure_ascii=False)))
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://so.eastmoney.com/"})
    t = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")
    data = json.loads(t[t.find('{'): t.rfind('}') + 1])
    return [(a.get('date', '')[:16], a['title'], a['url'])
            for a in data['result']['cmsArticleWebOld']]

for d, t_, u in em_search("烽火通信 半年报"):
    print(f"[{d}] {t_}\n  {u}")
```

要点：
- 必须带 Referer，否则可能空返回
- `sort: "time"` 拿最新；关键词带公司名+代码/事件词，避免同名噪音
- 找不到正文级公告详情时，用"盘后公告集锦"类新闻 URL 兜底引用

## §3 已知失效/反爬源（勿浪费时间重试）

- `push2.eastmoney.com` 个股资金流：反爬（Remote end closed）→ 用板块资金/换手率/量比替代并标注 data_gap
- 巨潮 cninfo topSearch：orgId 静默退化（详见 `eastmoney-api-quirks.md`）
- 新浪滚动新闻 API：陈年缓存，弃用
