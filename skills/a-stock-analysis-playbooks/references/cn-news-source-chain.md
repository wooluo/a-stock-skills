# 中文财经快讯源链（Clash 挂掉也能跑）

2026-08-27 全链路实证。背景：本机 Clash(7890) 已死但 GNOME 代理仍指向它 → 所有依赖代理的源连锁失效。以下按"当天的实测结果"记录。

## 失败记录表（2026-08-27，勿重复踩）

| 源 | 现象 | 结论 |
|---|---|---|
| Google News RSS (`news.google.com/rss/search?q=...&hl=en-US`) | http=000 size=0（代理死） | 仅在代理健康时可用；用前先 `curl -m3 -x http://127.0.0.1:7890 https://www.google.com` 探活 |
| 新浪搜索 `search.sina.com.cn/?q=...&c=news` | 301 跳转，加 -L 后 200 但 443B 空壳 | 无用，弃 |
| Bing 新闻 `cn.bing.com/news/search?q=...` | 200 + 65KB，但正则提取标题 0 命中 | JS 渲染，curl/正则路线死路；别再调正则 |
| 浏览器工具（browser_navigate） | ERR_CONNECTION_CLOSED | GNOME 代理 manual 指向死 Clash 时浏览器被劫持；先修代理再谈浏览器 |
| 新浪滚动 `feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2510` | **http 200 + 50 条——但全是 2024 年陈货** | ⚠️ 最危险的陷阱：接口"正常"但内容过期。必须检查 `ctime` 时间戳再信任 |

## ✅ 主力：东财搜索 API（直连可用，无需代理）

按时间倒序的中文财经资讯，覆盖央视/新华社/界面/财联社/期货日报等通讯社稿，是核实"最近3-7天发生了什么"的最可靠直连源。

```python
import json, urllib.request, urllib.parse

def em_search(kw, size=12):
    """东财资讯搜索：返回 [(title, mediaName, date, url)]"""
    param = {"uid":"","keyword":kw,"type":["cmsArticleWebOld"],"client":"web",
             "clientType":"web","clientVersion":"curr",
             "param":{"cmsArticleWebOld":{"searchScope":"default","sort":"time",
                        "pageIndex":1,"pageSize":size,"preTag":"","postTag":""}}}
    url = ("https://search-api-web.eastmoney.com/search/jsonp?cb=cb&param="
           + urllib.parse.quote(json.dumps(param, ensure_ascii=False)))
    req = urllib.request.Request(url, headers={
        'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126',
        'Referer':'https://so.eastmoney.com/'})
    txt = urllib.request.urlopen(req, timeout=15).read().decode('utf-8','ignore')
    data = json.loads(txt[txt.find('{'):txt.rfind('}')+1])   # 剥 JSONP 外壳
    return [(a.get('title',''), a.get('mediaName',''), a.get('date',''), a.get('url',''))
            for a in data.get('result',{}).get('cmsArticleWebOld',[])]
```

用法要点：
- **关键词矩阵**：单次搜索是语义松散匹配（"土耳其 叙利亚 同盟"会混入无关个股稿）。用 3-4 组不同关键词交叉，从各组结果里挑命中项拼时间线
- `sort:"time"` 按时间排（默认相关性会把旧闻顶上来）；`date` 字段是 `2026-08-26 11:35:28` 格式，直接可读
- 每组 size=10~15 够用；翻页用 `pageIndex`

### 文章正文抓取（东财文章页）

```python
html = urllib.request.urlopen(urllib.request.Request(url, headers={
    'User-Agent':'Mozilla/5.0','Referer':'https://finance.eastmoney.com/'}), timeout=15
).read().decode('utf-8','ignore')
import re
m = (re.search(r'"content":"(.*?)","showTime', html, re.S)
     or re.search(r'<div[^>]*id="ContentBody"[^>]*>(.*?)</div>', html, re.S))
body = re.sub(r'<[^>]+>', '', m.group(1)) if m else ''
```

正文里是通讯社通稿全文（如央视稿），比标题可靠得多——**核实关键事实（谁打了谁/协议条款）必须读正文，标题会标题党**。

## ✅ 商品/外盘报价（新浪期货，直连）

```python
# hf_OIL=布伦特 hf_CL=WTI hf_GC=纽约金（Comex主连）
req = urllib.request.Request('https://hq.sinajs.cn/list=hf_OIL,hf_GC,hf_CL',
    headers={'Referer':'https://finance.sina.com.cn','User-Agent':'Mozilla/5.0'})
raw = urllib.request.urlopen(req, timeout=15).read().decode('gbk')
# 每行: var hq_str_hf_XXX="86.259,,86.180,86.200,86.880,85.320,16:27:02,...,2026-08-27,...";
# 逗号分隔: [0]=现价 [6]=时间(北京时间) [12]=日期
```

用途：Step 2 市场定价验证。事件刷屏但油金在跌 = 市场定价缓和，与"升级"叙述直接矛盾。

## 探活顺序建议（新会话冷启动）

1. `curl -m3 -o /dev/null -w "%{http_code}" -x http://127.0.0.1:7890 https://www.google.com` → 000=Clash死，只走直连源；200=可用海外源
2. Clash 死 → 直接上东财搜索API，别在 Google RSS/浏览器上浪费轮次
3. 任何"滚动/快讯"类接口先验证内容时间戳（ctime/date 字段），再当新闻源用
