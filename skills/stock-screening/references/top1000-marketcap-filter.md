# 市值前1000过滤方案

## 用户纪律

用户明确要求：**只在市值排名前1000只股票里筛选**，后面的垃圾票一律不碰。
原因：小市值票流动性差、易被操纵，属于"无人区"。
第1000名市值约195亿（2026-08-06数据，中原证券）。

## 获取市值前1000名单

### 方法A：新浪排行API（✅ 推荐，稳定可靠）

```python
import json, urllib.request, time

def fetch_top1000_sina():
    """从新浪API按总市值降序拉取前1000只"""
    all_stocks = []
    for page in range(1, 11):  # 10页 × 100 = 1000
        url = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/'
               f'json_v2.php/Market_Center.getHQNodeData?page={page}&num=100'
               f'&sort=mktcap&asc=0&node=hs_a&symbol=&_s_r_a=sort')
        req = urllib.request.Request(url, headers={
            'Referer': 'https://finance.sina.com.cn',
            'User-Agent': 'Mozilla/5.0'
        })
        resp = urllib.request.urlopen(req, timeout=10)
        items = json.loads(resp.read().decode('utf-8'))
        if not items:
            break
        for item in items:
            all_stocks.append({
                'code': item['code'],      # 6位代码
                'name': item['name'],
                'mktcap': item['mktcap'],   # 万元
            })
        time.sleep(0.3)  # 限频
    return all_stocks
```

**字段说明**：
- `code`: 6位股票代码（无sh/sz前缀）
- `name`: 股票名称
- `mktcap`: 总市值，单位**万元**，需 `/10000` 转亿
- `nmc`: 流通市值，单位万元
- `trade`: 现价
- `changepercent`: 涨跌幅%

**排序字段陷阱**：
- `sort=mktcap` ✅ 正确按总市值降序
- `sort=nmc` → 按流通市值排序
- `sort=marketcapital` ❌ 不工作，返回乱序

### 方法B：东方财富API（⚠️ 不稳定，IPv6问题）

```python
# 东财 push2 API — 可能因IPv6被断连
url = (f'http://push2.eastmoney.com/api/qt/clist/get'
       f'?pn={pn}&pz=100&po=1&np=1&fltt=2&invt=2'
       f'&fid=f20&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23'
       f'&fields=f12,f14,f20')
# f12=代码, f14=名称, f20=总市值(元)
# ⚠️ Python urllib走IPv6时经常 RemoteDisconnected
# ⚠️ curl -4 偶尔可用但有时返回502
# ⚠️ 限流严重，连续请求多页容易全挂
```

**结论**：东财API不可靠，优先用新浪。

## 在V9.1扫描器中应用过滤

### 方式1：后处理过滤（推荐）

先跑标准V9.1扫描器（全市场），然后对输出结果用top1000名单过滤：

```python
# 1. 拉取市值前1000
top1000 = fetch_top1000_sina()
top1000_codes = set(s['code'] for s in top1000)

# 2. 对V9.1扫描结果过滤
filtered = [r for r in results if r['code'] in top1000_codes]
```

### 方式2：修改扫描器只扫前1000

直接在扫描器循环中加入白名单检查，跳过不在top1000的股票：

```python
for fname in files:
    code = fname.replace('.json', '')
    if code not in top1000_codes:
        continue  # 跳过前1000以外的票
    # ... 正常V9.1评分逻辑
```

### 完整扫描脚本模板

见 `scripts/v91_top1000_scan.py` — 一个可直接运行的纯stdlib脚本：
- 从新浪API拉取市值前1000
- 从腾讯API拉上证K线判断大盘MA10
- 在本地K线缓存中对前1000只跑V9.1评分
- 输出TOP25候选表

## 性能数据（2026-08-06）

- 市值前1000中本地有K线缓存：989只（11只无缓存）
- V9.1过滤后命中：60只（量比<1.0过滤373只，超买过滤145只）
- 全市场扫描vs前1000扫描：命中数从200+降到60，质量显著提升
