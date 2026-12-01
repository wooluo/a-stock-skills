#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_weekly_cache.py — 从日K缓存重采样生成周K缓存（零依赖）

用法:
    python3 scripts/build_weekly_cache.py \
        [--src $KLINE_CACHE] [--dst $KLINE_CACHE Weekly 路径]

输入: 每码一 JSON 的日K缓存（KLINE_CACHE，字段 date/open/high/low/close/volume）
输出: 同构周K缓存（ISO 周聚合；bar 日期 = 周最后交易日；volume 单位 = 股）
"""

import argparse
import datetime
import json
import os


def iso_week_key(date_str):
    d = datetime.date.fromisoformat(date_str)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def resample(bars):
    """日K list[dict] → 周K list[dict]（ISO 周聚合）。"""
    out = {}
    for b in bars:
        try:
            k = iso_week_key(b["date"])
        except (KeyError, ValueError):
            continue
        w = out.get(k)
        if w is None:
            out[k] = {"date": b["date"], "open": b["open"], "high": b["high"],
                      "low": b["low"], "close": b["close"], "volume": b.get("volume", 0)}
        else:
            w["date"] = b["date"]            # bar日期=周最后交易日
            w["high"] = max(w["high"], b["high"])
            w["low"] = min(w["low"], b["low"])
            w["close"] = b["close"]
            w["volume"] += b.get("volume", 0)
    return [out[k] for k in sorted(out)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.environ.get("KLINE_CACHE", ""), help="日K缓存目录（每码一JSON）")
    ap.add_argument("--dst", default="", help="周K输出目录（缺省 <src>_weekly）")
    ap.add_argument("--codes", default="", help="只处理指定代码（逗号分隔），缺省全部")
    a = ap.parse_args()
    if not a.src or not os.path.isdir(a.src):
        raise SystemExit("❌ 请用 --src 或环境变量 KLINE_CACHE 指定日K缓存目录")
    dst = a.dst or a.src.rstrip("/") + "_weekly"
    os.makedirs(dst, exist_ok=True)

    if a.codes:
        files = [c.strip() + ".json" for c in a.codes.split(",") if c.strip()]
    else:
        files = [f for f in os.listdir(a.src) if f.endswith(".json")]

    ok = 0
    for f in files:
        src_p = os.path.join(a.src, f)
        try:
            d = json.load(open(src_p, encoding="utf-8"))
            bars = d.get("klines") if isinstance(d, dict) else d
            if not bars:
                continue
            weekly = resample(bars)
            if isinstance(d, dict):
                d["klines"] = weekly
                d["resampled"] = "weekly-iso"
            else:
                d = weekly
            json.dump(d, open(os.path.join(dst, f), "w", encoding="utf-8"),
                      ensure_ascii=False)
            ok += 1
        except Exception as e:
            print(f"  ⚠️ {f}: {e}")
    print(f"[ok] 周K缓存 → {dst}  完成 {ok}/{len(files)} 只")


if __name__ == "__main__":
    main()
