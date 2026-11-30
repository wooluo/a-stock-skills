# 日K缺口批量补数·两遍法 + 树莓派MySQL增量同步（2026-09-28实战）

> 场景：缓存停在2026-08-21、当天是周一09-28且**未收盘**（14:44），用户要求"补缺K线+量化同步树莓派"。
> 核心矛盾：增量更新器只追加不修正 → 盘中拉数=当日半根bar**永久污染**缓存。

## 1. 盘点基线（动手前必做）

```python
# 本机JSON缓存终点抽样（随机12-20只，Counter看分布）
import json, glob, random
from collections import Counter
files = random.sample(glob.glob('~/oddindicators/data/klines_cache/*.json'), 12)
# K线是dict格式: {date,open,high,low,close,volume}，注意data可能是dict(klines键)或list
dates = Counter(json.load(open(f))['klines'][-1]['date'] for f in files)
```

树莓派MySQL基线（同步前必查，凭据在 `scripts/daily_sync.py` 内，勿复制进文档）：
```python
import pymysql
conn = pymysql.connect(host='<PI-IP>', port=3306, user='stock', ..., database='astock')
cur.execute('SELECT MAX(trade_date), COUNT(*) FROM kline_daily')
# 2026-09-28实测: 1603万行, 最新2026-09-24 —— 比T490 JSON(08-21)还新!
```

⚠️ **派MySQL可能比本机JSON新**（存在多条喂入链路）。不是错误：daily_sync 增量只插
`> db_latest` 的行，两端衔接安全。但**必须先知道两端终点**再动手，否则无法判断补哪段。

## 2. 两遍法纪律（未收盘时的铁律）

**为什么不能一遍拉到今天**：`update_klines_incremental.py` 的 `update_one` 只追加
`r[0] > last_date` 的bar、不修正已有bar。盘中拉的"今天"bar是14:xx的现价+半天量，
落库后**明天也不会被修掉**（唯一自愈路径：重叠日close差>2%触发全量重拉，日内价差通常到不了）。

| 遍 | 时机 | 脚本头部日期 | 拉取范围 |
|----|------|------------|---------|
| 1 | 随时 | END=上一已完成交易日(如周五09-25)，**TODAY=END+1(09-26)** | 缺口→周五 |
| 2 | **15:03后**（等1分钟落盘） | END=当日(09-28)，**TODAY=次日(09-29)** | 周五→当日完整bar |

### ⛔ 腾讯end排他语义（2026-09-28实战踩坑，静默出错最阴险）

`param={code},day,{start},{end},{count},` 返回的最后一根bar**严格小于end**：
- 设 TODAY=END=09-25 → 实际只拉到 09-24，**日志照样 ok: 4448 全绿无任何报错**
- 发现方法：补完后抽样终点 Counter 全是"目标日的前一交易日"即中招
- 正确约定：**TODAY = END + 1**（原脚本 08-22/08-21 正是此意；接力脚本sed两常量都要写对）
- 与截断防御 `r[0] <= TODAY` 自洽：TODAY=END+1 时正常bar不会被误杀，只拦"未来"bar

### ⚠️ 腾讯限流实测（8线程场景）

- 8线程连打约 **4450只**后开始全量 fail（fetch_tx 返 None，非501错误码），此前一路全ok
- 修复：`ThreadPoolExecutor(max_workers=3)` + fetch失败重试前 `time.sleep(2.5)` 退避
- 对照：单线程串行的老阈值是"~2300次/批后501"（见SKILL.md双源段落）——并发越高触发越晚但触发后全批报废

第一遍5570只/8线程约15-25分钟，跑完常已过收盘 → 两遍自然衔接。

## 3. 截断防御补丁（必打）

fetch_tx 是三条拉取路径的公共出口（增量拼接 / 价格不匹配全量重拉 / add_missing新股全量）。
在出口统一截断，防数据源无视end参数多给未完成bar：

```python
# fetch_tx 尾部，原: return out
return [r for r in out if r[0] <= TODAY]   # TODAY=本次认定的最后有效交易日
```

不逐路径打补丁的原因：全量重拉分支 `fetch_tx(code,'','',1200)` 和新股
`fetch_tx(code,'','',1000)` 都会默认拉到"现在"，出口截断一次全覆盖。

## 4. 文件槽名纪律

`update_klines_incremental.py` 的输出文件名带历史日期但**是稳定槽名，⛔禁止改名**：
- `data/sina_all_20260821.json` ← 被 `scripts/sina_update.py` 按名引用
- `data/top1000_mktcap_20260821.json` ← 被 `scripts/backtest_v10_battle.py` 按名引用

每次跑只改头部 `TODAY`/`END` 两个常量，槽文件名视为接口契约。

## 5. 收盘后接力自动化（finish_today.sh 模式）

挂两个后台任务（background=true + notify_on_complete=true）：
1. 第一遍增量直接跑；
2. 接力脚本：`while pgrep -f update_klines_incremental; sleep 20` 等第一遍 →
   `while [ $(date +%H%M) -lt 1503 ]; sleep 30` 等收盘 → sed 改日期 → 第二遍 →
   `daily_sync.py` → 验证。

注意：接力脚本自身进程名不含目标串，pgrep 不会自杀等待。

## 6. 树莓派MySQL增量同步（daily_sync.py）

```bash
python3 scripts/daily_sync.py              # 增量K线（日常用这个）
python3 scripts/daily_sync.py --full       # 全量
python3 scripts/daily_sync.py --positions  # 持仓
python3 scripts/daily_sync.py --indicators # 技术指标
```

增量机制（幂等，可重跑）：
- 逐文件比 **mtime日期 vs DB最新trade_date**，`file_mtime <= db_latest` 跳过
- 只插 `td > db_latest` 的行 + `ON DUPLICATE KEY UPDATE`（open/high/low/close/volume）
- ⚠️ `volume < 100` 的行直接丢弃（极低量bar不入库，设计如此）
- 凭据/配置硬编码在脚本内 MYSQL_CONFIG（host=<PI-IP>, db=astock）

派上相关表（2026-09-28基线）：kline_daily 1603万行、indicators_daily 90万、
stock_info 5357、money_flow/position/buy_candidates 等14张表。

## 7. 完成验证（双端终点）

```python
# 本地: 随机20只终点Counter → 应全部=最新交易日(退市/停牌除外)
# 派:   MAX(trade_date) + COUNT(*) WHERE trade_date >= 补数起点
```

## 8. 同步通道全景（三通道勿混）

| 通道 | 载体 | 工具 | 用途 |
|------|------|------|------|
| JSON文件库 | 派 `~/stock_data/klines_cache/` | rsync（不带--delete） | 文件级备份/派上直读 |
| Redis | 派 127.0.0.1:6379 | 行情管线自身 | 管线硬依赖，非同步目标 |
| MySQL | 派 3306/astock | `daily_sync.py` | 量化查询/指标计算 |
