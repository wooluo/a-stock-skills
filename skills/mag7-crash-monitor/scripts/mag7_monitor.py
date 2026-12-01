#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mag7_monitor.py — M10 美股巨头实时监控（Mag7 + SPCX + MSTR + ARM）

数据源: 新浪美股 hq.sinajs.cn（免费，需 Referer 头）
用法:
    python3 mag7_monitor.py full     # 全量表格（默认）
    python3 mag7_monitor.py alert    # 仅输出触发告警的标的

告警阈值（与 SKILL.md 一致）:
    52周高回撤 >10% ⚠️ / >15% 🔴 / >20% 技术性熊市
    日跌幅 >3% ⚠️ / >5% 🔴

零第三方依赖。历史快照写包内 .cache/history.json（保留90天）。
注: SPCX 等部分新股可能无行情返回，输出中标记 N/A 属正常。
"""

import json
import os
import sys
import time
import urllib.request

TICKERS = ["msft", "nvda", "tsla", "amzn", "googl", "meta", "aapl",
           "spcx", "mstr", "arm"]

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".cache")
HISTORY = os.path.join(CACHE, "history.json")
KEEP_DAYS = 90


def fetch_quotes():
    url = "https://hq.sinajs.cn/list=" + ",".join(f"gb_{t}" for t in TICKERS)
    req = urllib.request.Request(url, headers={
        "Referer": "https://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0 (mag7-monitor)",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        raw = r.read().decode("gbk", errors="replace")
    out = {}
    for line in raw.splitlines():
        m = line.split('="')
        if len(m) != 2 or not m[0].startswith("var hq_str_gb_"):
            continue
        code = m[0].replace("var hq_str_gb_", "").strip()
        f = m[1].rstrip('";').split(",")
        if len(f) < 10 or not f[1]:
            out[code] = None
            continue
        # gb_ 字段: 0名称 1最新价 2涨跌幅% 3时间 4涨跌额 5开 6高 7低 8 52周高 9 52周低
        # 13附近为PE、25附近为市值（亿USD）——新浪不定期调整，高序位仅尽力而为
        def fl(x):
            try:
                return float(x)
            except (ValueError, TypeError):
                return None
        out[code] = {
            "name": f[0], "price": fl(f[1]), "change_pct": fl(f[2]),
            "time": f[3], "open": fl(f[5]), "high": fl(f[6]), "low": fl(f[7]),
            "high_52w": fl(f[8]), "low_52w": fl(f[9]),
            "pe": fl(f[13]) if len(f) > 13 else None,
            "mktcap_yi": fl(f[25]) if len(f) > 25 else None,
        }
    return out


def drawdown(q):
    """52周高回撤 %（正数=回撤幅度）"""
    if not q or not q.get("price") or not q.get("high_52w"):
        return None
    return (1 - q["price"] / q["high_52w"]) * 100


def level(sym, v, thresholds):
    """thresholds: [(触发值, 等级⚠️/🔴/💀)]"""
    if v is None:
        return ""
    got = [lab for th, lab in thresholds if v >= th]
    return got[-1] if got else ""


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    try:
        quotes = fetch_quotes()
    except Exception as e:
        print(f"❌ 行情获取失败: {e}")
        sys.exit(2)

    dd_th = [(20, "💀熊市"), (15, "🔴"), (10, "⚠️")]
    day_th = [(5.0, "🔴"), (3.0, "⚠️")]
    alerts = []

    print(f"{'标的':<6}{'名称':<10}{'现价':>9}{'日涨跌':>8}{'52周回撤':>10}  信号")
    print("-" * 60)
    for t in TICKERS:
        q = quotes.get(t)
        if not q:
            print(f"{t.upper():<6}{'N/A':<10}{'—':>9}{'—':>8}{'—':>10}  （无行情）")
            continue
        dd = drawdown(q)
        chg = q.get("change_pct")
        sig = level(t, dd, dd_th) + level(t, abs(chg) if chg else None, [(5, ""), ][1:] or [])
        # 日跌信号单独算（负跌才告警）
        day_sig = ""
        if chg is not None and chg <= -3:
            day_sig = "🔴日大跌" if chg <= -5 else "⚠️日跌"
        sig = (level(t, dd, dd_th) + " " + day_sig).strip() or "—"
        print(f"{t.upper():<6}{q['name'][:9]:<10}{q['price']:>9.2f}{chg:>+8.2f}"
              f"{('%+.1f%%' % dd) if dd is not None else '—':>10}  {sig}")
        if dd is not None and dd >= 10:
            alerts.append(f"{t.upper()} 52周回撤 {dd:+.1f}%{level(t, dd, dd_th)}")
        if chg is not None and chg <= -3:
            alerts.append(f"{t.upper()} 日跌幅 {chg:+.2f}%{day_sig}")

    # MSFT+NVDA双杀确认信号
    m, n = quotes.get("msft"), quotes.get("nvda")
    if m and n and (m.get("change_pct") or 0) <= -3 and (n.get("change_pct") or 0) <= -3:
        alerts.append("💀 MSFT+NVDA 双杀（同步跌>3%）= AI泡沫破裂确认信号")

    # 历史快照
    try:
        os.makedirs(CACHE, exist_ok=True)
        hist = []
        if os.path.exists(HISTORY):
            hist = json.load(open(HISTORY, encoding="utf-8"))
        cutoff = time.time() - KEEP_DAYS * 86400
        hist = [h for h in hist if h.get("ts", 0) >= cutoff]
        hist.append({"ts": time.time(),
                     "date": time.strftime("%Y-%m-%d %H:%M"),
                     "quotes": {t: quotes.get(t) for t in TICKERS}})
        json.dump(hist, open(HISTORY, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass

    if mode == "alert":
        print()
        if alerts:
            print("🚨 告警:")
            for a in alerts:
                print("  -", a)
        else:
            print("✅ 无告警触发")
        sys.exit(1 if alerts else 0)


if __name__ == "__main__":
    main()
