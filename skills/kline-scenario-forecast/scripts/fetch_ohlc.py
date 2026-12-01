#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_ohlc.py — 零依赖行情采数（东方财富公开K线接口，无鉴权）

用途：无 MCP 行情工具的环境（如 WorkBuddy 沙盒）也能跑通 K线情景推演 skill。
输出与 gen_forecast.py 输入契约兼容的 candles JSON。

口径提醒：不同数据源的「前复权」锚点可能不同，绝对价位会有差异——
但一根K线内部的开高低收自洽、MA 与现价锚定同源，画推演图不受影响。
⚠️ 同一张图的所有数据必须来自同一数据源，禁止混用。

CLI:
    python3 fetch_ohlc.py --code 300308            # A股（6位代码，自动识别沪深）
    python3 fetch_ohlc.py --code 000300 --index    # 指数（1.000xxx沪 / 0.399xxx深）
    python3 fetch_ohlc.py --code 300308 --start 2026-09-01 --end 2026-12-01 --out k.json
输出: stdout JSON {"code","name","candles":[[date,open,high,low,close],...],"source"}
"""

import argparse
import json
import urllib.request


def secid(code: str, is_index: bool) -> str:
    code = code.strip()
    if is_index:
        return ("1." if code.startswith("000") else "0.") + code
    if code.startswith("6"):
        return "1." + code          # 沪市股票/基金
    return "0." + code              # 深市 0/3 开头（北交所 4/8 亦归 0，个别标的需人工核对）


def fetch(code: str, start: str, end: str, is_index: bool, fqt: str = "1"):
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get"
           f"?secid={secid(code, is_index)}&fields1=f1,f2,f3,f4,f5"
           "&fields2=f51,f52,f53,f54,f55,f56,f57"
           f"&klt=101&fqt={fqt}&beg={start.replace('-', '')}&end={end.replace('-', '')}"
           "&_=" + start)
    req = urllib.request.Request(url, headers={"User-Agent": "kline-scenario-forecast/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read().decode("utf-8"))
    data = d.get("data") or {}
    candles = []
    for line in data.get("klines") or []:
        p = line.split(",")
        # fields2 顺序: f51日期,f52开,f53收,f54高,f55低,f56量,f57额
        candles.append([p[0], float(p[1]), float(p[3]), float(p[4]), float(p[2])])
    return {"code": code, "name": data.get("name", ""), "source": "eastmoney(push2his) fqt=" + fqt,
            "candles": candles}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True, help="6位代码")
    ap.add_argument("--start", default="20260801")
    ap.add_argument("--end", default="20261231")
    ap.add_argument("--index", action="store_true", help="是指数")
    ap.add_argument("--fqt", default="1", choices=["0", "1", "2"], help="复权: 0不复权 1前复权 2后复权")
    ap.add_argument("--out", default=None, help="写文件（缺省打印stdout）")
    a = ap.parse_args()
    out = fetch(a.code, a.start, a.end, a.index, a.fqt)
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"[ok] {a.out}  {len(out['candles'])}根  最新收盘 {out['candles'][-1][4] if out['candles'] else '—'}", file=__import__('sys').stderr)
    else:
        print(text)


if __name__ == "__main__":
    main()
