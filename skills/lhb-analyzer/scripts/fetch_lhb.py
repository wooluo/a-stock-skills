#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_lhb.py — 龙虎榜数据采集（东方财富 datacenter API，零依赖）

用法:
    python3 fetch_lhb.py                          # 最近一个交易日全市场龙虎榜
    python3 fetch_lhb.py --date 2026-11-27        # 指定交易日
    python3 fetch_lhb.py --code 300502            # 查某股近3个月上榜记录
    python3 fetch_lhb.py --date 2026-11-27 --json # 原始JSON（供 lhb-analyzer 分析）

字段: 代码/名称/涨跌幅/龙虎榜净买额/龙虎榜买入额/成交额/换手率/上榜原因/营业部明细(净额TOP5)
"""

import argparse
import datetime
import json
import urllib.request

API = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
       "?reportName=RPT_DAILYBILLBOARD_DETAILSNEW"
       "&columns=ALL&pageSize=200&pageNumber={page}"
       "&sortColumns=BILLBOARD_NET_AMT&sortTypes=-1&source=WEB&client=WEB")


def _get(url):
    req = urllib.request.Request(url, headers={
        "Referer": "https://data.eastmoney.com/stock/tradedetail.html",
        "User-Agent": "Mozilla/5.0 (fetch-lhb)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def last_trade_date(today=None):
    """往前找最近一个有龙虎榜数据的交易日（周末/节假日自动回退）。"""
    d = datetime.date.fromisoformat(today) if today else datetime.date.today()
    for _ in range(10):
        q = _get(API.format(page=1) +
                 f"&filter=(TRADE_DATE%3D'{d.isoformat()}')")
        if q.get("result") and q["result"].get("data"):
            return d.isoformat()
        d -= datetime.timedelta(days=1)
    raise SystemExit("近10天无龙虎榜数据")


def fetch_day(date, page=1):
    q = _get(API.format(page=page) + f"&filter=(TRADE_DATE%3D'{date}')")
    res = q.get("result") or {}
    return res.get("data") or [], (res.get("pages") or 1)


def fetch_stock(code, months=3):
    start = (datetime.date.today() - datetime.timedelta(days=months * 30)).isoformat()
    url = (API.format(page=1) +
           f"&filter=(SECURITY_CODE%3D%22{code}%22)(TRADE_DATE%3E%3D'{start}')")
    q = _get(url)
    return (q.get("result") or {}).get("data") or []


def show(rows, raw=False):
    if raw:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    print(f"{'代码':<8}{'名称':<10}{'涨跌%':>8}{'净买额(亿)':>10}{'买入额(亿)':>10}  上榜原因")
    print("-" * 92)
    for r in rows:
        def yi(k):
            v = r.get(k)
            return f"{v/1e8:.2f}" if isinstance(v, (int, float)) else "—"
        reason = (r.get("EXPLANATION") or "")[:22]
        print(f"{r.get('SECURITY_CODE',''):<8}{r.get('SECURITY_NAME_ABBR',''):<10}"
              f"{r.get('CHANGE_RATE', 0):>8.2f}{yi('BILLBOARD_NET_AMT'):>10}{yi('BILLBOARD_BUY_AMT'):>10}  {reason}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD，缺省最近交易日")
    ap.add_argument("--code", default=None, help="查单股上榜记录")
    ap.add_argument("--json", action="store_true", help="输出原始JSON")
    a = ap.parse_args()

    if a.code:
        rows = fetch_stock(a.code)
        show(rows, a.json)
        return
    date = a.date or last_trade_date()
    rows, pages = fetch_day(date)
    all_rows = list(rows)
    for p in range(2, pages + 1):          # pageSize=200 一般1页够
        more, _ = fetch_day(date, p)
        all_rows += more
    all_rows.sort(key=lambda r: r.get("BILLBOARD_NET_AMT") or 0, reverse=True)
    print(f"# 龙虎榜 {date}  共{len(all_rows)}只（按净买额排序）\n")
    show(all_rows, a.json)


if __name__ == "__main__":
    main()
