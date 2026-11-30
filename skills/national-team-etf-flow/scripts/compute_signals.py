#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compute_signals.py — 国家队ETF资金动态 · 信号计算层（骨架分）

原则（继承 UZI-Skill 工作流）：脚本只做"看数字给分"的机械骨架分，
最终判断必须由 agent 在 agent_analysis.json 里补定性评语并覆写叙事。

维度体系（8维，衡量"国家队资金活跃度/异常度"，1-10 分，分越高越异常）:
  1_disclosure_trend   汇金+证金披露持仓动量（季度披露，滞后）
  2_flow_momentum      份额净申赎动量（20日累计净申赎的历史分位）
  3_flow_scale         单日申赎规模异动（近20日最大单日净申赎分位）
  4_volume_activity    成交活跃度（成交额历史分位）
  5_price_context      指数量价语境（指数位置与近期涨跌）
  6_derivatives        IF衍生品面板（基差分位/持仓量变化/多空比）——仅 hs300
  7_margin_sentiment   融资余额动量（杠杆资金 20 日变化分位）
  8_cross_etf_consensus 组内一致性（同向申赎的ETF占比）

CLI:
    python3 compute_signals.py --index hs300 [--tail 260] [--etf 510300]
    输出: stdout JSON + 写 .cache/ww/signals_{index}.json
"""

import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 支持 python3 -I 隔离运行

import wwfetch as ww

# 分位计算基准起点（与站点口径一致：2024-01-01 起的本历史分位）
PCT_START = "2024-01-01"

DIMENSIONS = [
    ("1_disclosure_trend", 0.15, "汇金+证金披露持仓动量（季度披露，滞后约一季度）"),
    ("2_flow_momentum", 0.20, "份额净申赎动量（20日累计，组内加权）"),
    ("3_flow_scale", 0.15, "单日申赎规模异动（近20日最大单日净申赎分位）"),
    ("4_volume_activity", 0.10, "成交活跃度（成交额历史分位）"),
    ("5_price_context", 0.10, "指数量价语境（指数位置/近20日涨跌）"),
    ("6_derivatives", 0.10, "IF衍生品面板（基差/持仓/多空比）——仅沪深300组"),
    ("7_margin_sentiment", 0.10, "融资余额动量（杠杆资金20日变化）"),
    ("8_cross_etf_consensus", 0.10, "组内同向申赎一致性"),
]


# ---------------- 工具 ----------------

def pct_rank(values, x):
    """x 在 values 中的分位（0-100）。忽略 None。"""
    vals = [v for v in values if v is not None]
    if not vals or x is None:
        return None
    below = sum(1 for v in vals if v <= x)
    return round(below / len(vals) * 100, 1)


def window(rows, key):
    """提取非空数值序列。"""
    return [r.get(key) for r in rows if r.get(key) is not None]


def since(rows, key, start=PCT_START):
    return [r.get(key) for r in rows if r.get("date", "") >= start and r.get(key) is not None]


def fmt(v, nd=2):
    return None if v is None else round(v, nd)


def safe_sum(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) if xs else None


def safe_mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


# ---------------- 单 ETF 信号 ----------------

def etf_signals(payload, tail_for_pct=260):
    """对单只 ETF 计算: 份额/净申赎/成交额信号 + 披露动量。payload 为 fetch_etf 输出。"""
    meta = payload.get("meta", {})
    series = payload.get("series", []) or []
    disclosures = payload.get("disclosures", []) or []

    # 分位基准（2024-01-01 起）
    hist_flow = since(series, "qfq_delta_units_yi")
    hist_turn = since(series, "etf_qfq_turnover_est_yi")
    recent = series[-20:] if len(series) >= 20 else series
    last5 = series[-5:] if len(series) >= 5 else series

    units_last = window(series, "qfq_total_units_yi")
    delta_last5 = window(last5, "qfq_delta_units_yi")

    # 净申赎金额估算：份额变动 × 当日均价（缺失时退回前复权收盘价，站内同口径）
    def flow_of(r):
        d = r.get("qfq_delta_units_yi")
        p = r.get("etf_qfq_avg_price_est") or r.get("etf_qfq_close")
        if d is not None and p:
            return round(d * p, 2)
        return None

    flows_5d = [flow_of(r) for r in last5]
    flows_hist = [(r["date"], flow_of(r)) for r in series]
    flows_hist = [(dt, f) for dt, f in flows_hist if f is not None]

    flow_5d_sum = safe_sum(flows_5d)
    flow_20d = safe_sum([flow_of(r) for r in (series[-20:] if len(series) >= 20 else series)])

    # 近20日最大单日净申赎（绝对值）的分位
    max_abs_flow_recent = max((abs(f) for _, f in flows_hist[-20:]), default=None)
    flow_pct_values = sorted(abs(f) for _, f in flows_hist)
    max_flow_pct = pct_rank(flow_pct_values, max_abs_flow_recent) if max_abs_flow_recent is not None else None

    # 连续净申赎方向天数（以最新一天为锚往回数同号天数）
    streak = 0
    streak_sign = 0
    for r in reversed(series):
        d = r.get("qfq_delta_units_yi")
        if d is None:
            break
        s = 1 if d > 0 else (-1 if d < 0 else 0)
        if s == 0:
            break
        if streak == 0:
            streak_sign = s
            streak = 1
        elif s == streak_sign:
            streak += 1
        else:
            break

    # 成交额
    turn_last = window(series[-1:], "etf_qfq_turnover_est_yi")
    turn_5d_avg = safe_mean(window(last5, "etf_qfq_turnover_est_yi"))
    turn_pct_last = pct_rank(hist_turn, turn_last[0]) if turn_last else None
    turn_pct_5d = pct_rank(hist_turn, turn_5d_avg) if turn_5d_avg is not None else None

    # 披露动量（汇金+证金合并口径，季度）
    disc_events = []
    prev = None
    for d in disclosures:
        ev = {"report_date": d.get("report_date"),
              "combined_ratio_pct": d.get("combined_ratio_pct"),
              "combined_value_yi": d.get("combined_value_yi")}
        if prev:
            ev["value_delta_yi"] = fmt((d.get("combined_value_yi") or 0) - (prev.get("combined_value_yi") or 0))
            ev["ratio_delta_pct"] = fmt((d.get("combined_ratio_pct") or 0) - (prev.get("combined_ratio_pct") or 0))
        disc_events.append(ev)
        prev = d

    # 单日申赎解读标签
    last_delta = window(series[-1:], "qfq_delta_units_yi")
    flags = []
    if max_flow_pct is not None and max_flow_pct >= 95:
        flags.append("近20日出现历史级单日申赎异动")
    if turn_pct_5d is not None and turn_pct_5d >= 90:
        flags.append("近5日成交额进入高分区")
    if streak >= 5 and streak_sign > 0:
        flags.append(f"连续{streak}日净申购")
    if streak >= 5 and streak_sign < 0:
        flags.append(f"连续{streak}日净赎回")

    return {
        "code": meta.get("code"), "name": meta.get("name"), "manager": meta.get("manager"),
        "display_group": meta.get("display_group"),
        "latest_date": (series[-1].get("date") if series else None),
        "units_latest_yi": fmt(units_last[-1]) if units_last else None,
        "delta_units_5d_yi": fmt(safe_sum(delta_last5)),
        "flow_amount_5d_yi": fmt(flow_5d_sum),
        "flow_amount_20d_yi": fmt(flow_20d),
        "max_single_day_flow_pct": max_flow_pct,
        "flow_streak_days": streak,
        "flow_streak_sign": streak_sign,
        "turnover_pct_latest": turn_pct_last,
        "turnover_pct_5d_avg": turn_pct_5d,
        "flags": flags,
        "disclosures": disc_events,
        "disclosure_latest": disc_events[-1] if disc_events else None,
    }


# ---------------- 骨架分 ----------------

def score_disclosure(etf_rows):
    """组内最新披露期相对上期的合计披露金额变动（亿）。"""
    deltas = []
    for e in etf_rows:
        d = e.get("disclosure_latest") or {}
        if d.get("value_delta_yi") is not None:
            deltas.append(d["value_delta_yi"])
    total = safe_sum(deltas)
    if total is None:
        return 5, "无披露变动数据"
    a = abs(total)
    if total > 0:
        s = 10 if a >= 100 else 8 if a >= 30 else 6 if a >= 10 else 5
        note = f"最新披露期汇金证金合计增持≈{total:.1f}亿"
    else:
        s = 2 if a >= 30 else 3 if a >= 10 else 4
        note = f"最新披露期汇金证金合计减持≈{total:.1f}亿"
    return s, note


def score_flow_momentum(group):
    agg = group.get("flow_amount_20d_yi")
    if agg is None:
        return 5, "无净申赎数据"
    a = abs(agg)
    s = 10 if a >= 200 else 8 if a >= 100 else 6 if a >= 50 else 5 if a >= 20 else 4
    direction = "净申购" if agg > 0 else "净赎回"
    return s, f"组内20日累计{direction}≈{agg:.0f}亿"


def score_flow_scale(etf_rows):
    pcts = [e.get("max_single_day_flow_pct") for e in etf_rows if e.get("max_single_day_flow_pct") is not None]
    if not pcts:
        return 5, "无单日异动数据"
    mx = max(pcts)
    s = 10 if mx >= 99 else 8 if mx >= 95 else 6 if mx >= 90 else 5 if mx >= 75 else 4
    return s, f"组内最高单日申赎异动分位 {mx:.1f}%"


def score_volume(etf_rows):
    pcts = [e.get("turnover_pct_5d_avg") for e in etf_rows if e.get("turnover_pct_5d_avg") is not None]
    if not pcts:
        return 5, "无成交分位数据"
    mx = max(pcts)
    s = 10 if mx >= 99 else 8 if mx >= 95 else 6 if mx >= 90 else 5 if mx >= 70 else 4
    return s, f"组内最高5日成交分位 {mx:.1f}%"


def score_price_context(turnover_rows):
    rows = turnover_rows[-60:] if len(turnover_rows) >= 60 else turnover_rows
    if len(rows) < 10:
        return 5, "指数数据不足"
    closes = window(rows, "close")
    ma60 = safe_mean(closes)
    last = closes[-1]
    r20 = (last / closes[-21] - 1) * 100 if len(closes) >= 21 else None
    s = 5
    note = f"指数{last:.0f}，20日涨跌{r20:+.1f}%" if r20 is not None else f"指数{last:.0f}"
    if ma60:
        pos = (last / ma60 - 1) * 100
        note += f"，相对60日均值{pos:+.1f}%"
        if pos < -3:
            s = 7  # 低位，护盘语境
        elif pos > 5:
            s = 6  # 高位，获利/出货语境
    if r20 is not None and r20 <= -5:
        s = max(s, 8)
    return s, note


def score_derivatives(if_panel):
    if not if_panel:
        return None, "该组无IF面板数据（沪深300专属）"
    basis = if_panel.get("basis_tail") or []
    act = if_panel.get("activity_tail") or []
    mem = if_panel.get("members_tail") or []
    notes, parts = [], []
    if basis:
        b = basis[-1]
        bp = b.get("same_dte_percentile")
        rate = b.get("basis_rate_pct")
        if bp is not None:
            a = abs(bp)
            parts.append(10 if a >= 95 else 8 if a >= 90 else 6 if a >= 75 else 4)
            notes.append(f"IF基差{rate:+.2f}%（{'升水' if (rate or 0) > 0 else '贴水'}），同DTE分位{bp:.0f}%")
    if act and len(act) >= 21:
        oi = window(act, "open_interest_wan")
        if len(oi) >= 21:
            chg = (oi[-1] / oi[-21] - 1) * 100
            a = abs(chg)
            parts.append(10 if a >= 15 else 8 if a >= 10 else 6 if a >= 5 else 4)
            notes.append(f"IF持仓量20日变化{chg:+.1f}%")
    if mem and len(mem) >= 2:
        m = mem[-1]
        long_w, short_w = m.get("top20_long_wan"), m.get("top20_short_wan")
        if long_w and short_w:
            ls = long_w / short_w
            notes.append(f"前20会员多空比{ls:.2f}（长{long_w:.0f}万/空{short_w:.0f}万手）")
    if not parts:
        return 5, "; ".join(notes) or "IF数据不足"
    return round(statistics.mean(parts)), "; ".join(notes)


def score_margin(margin_rows):
    rows = margin_rows[-20:] if len(margin_rows) >= 20 else margin_rows
    if len(rows) < 5:
        return 5, "融资数据不足"
    # 组口径字段为 etf_group_*（ETF融资余额）；单ETF端点为 financing_balance_yi；
    # 组端点另带 index_*（指数成分股融资余额，大盘杠杆情绪参照）
    key = None
    for k in ("etf_group_financing_balance_yi", "financing_balance_yi"):
        if rows[-1].get(k) is not None:
            key = k
            break
    if key is None:
        return 5, "融资余额字段缺失"
    bal = window(rows, key)
    chg = bal[-1] - bal[0]
    pct = pct_rank([abs(b - a) for a, b in zip(bal[:-1], bal[1:])], abs(chg)) if len(bal) > 2 else None
    s = 4
    if pct is not None:
        s = 10 if pct >= 95 else 8 if pct >= 90 else 6 if pct >= 75 else 4
    note = f"ETF组融资余额20日{chg:+.1f}亿（{bal[-1]:.1f}亿）"
    idx = window(rows, "index_financing_balance_yi")
    if len(idx) >= 2:
        note += f"；指数成分股融资余额20日{idx[-1]-idx[0]:+.0f}亿（{idx[-1]:.0f}亿）"
    return s, note


def score_consensus(etf_rows):
    signs = []
    for e in etf_rows:
        f = e.get("flow_amount_5d_yi")
        if f is not None and f != 0:
            signs.append(1 if f > 0 else -1)
    if len(signs) < 2:
        return 5, "同向性样本不足"
    pos = signs.count(1)
    dom = max(pos, len(signs) - pos) / len(signs)
    s = 10 if dom >= 1.0 else 8 if dom >= 0.75 else 6 if dom >= 0.6 else 4
    return s, f"{dom*100:.0f}%的ETF近5日同向申赎"


# ---------------- 主入口 ----------------

def compute(index_key: str, tail: int = 260, etf_filter=None, use_cache=True, cache_dir_override=None):
    b = ww.bundle(index_key, tail=0, use_cache=use_cache, cache_dir_override=cache_dir_override)
    etf_rows = [
        etf_signals({"meta": e["meta"], "disclosures": e["disclosures"], "series": e["series_tail"]})
        for e in b["etfs"]
    ]
    if etf_filter:
        f = str(etf_filter).zfill(6)
        etf_rows = [e for e in etf_rows if e["code"] == f] or etf_rows

    group = {
        "flow_amount_5d_yi": fmt(safe_sum([e["flow_amount_5d_yi"] for e in etf_rows])),
        "flow_amount_20d_yi": fmt(safe_sum([e["flow_amount_20d_yi"] for e in etf_rows])),
        "units_total_yi": fmt(safe_sum([e["units_latest_yi"] for e in etf_rows])),
    }

    dims = []
    sc, note = score_disclosure(etf_rows)
    dims.append(_dim("1_disclosure_trend", sc, note))
    sc, note = score_flow_momentum(group)
    dims.append(_dim("2_flow_momentum", sc, note))
    sc, note = score_flow_scale(etf_rows)
    dims.append(_dim("3_flow_scale", sc, note))
    sc, note = score_volume(etf_rows)
    dims.append(_dim("4_volume_activity", sc, note))
    sc, note = score_price_context(b["index_turnover_tail"])
    dims.append(_dim("5_price_context", sc, note))
    sc, note = score_derivatives(b.get("if_panel"))
    dims.append(_dim("6_derivatives", sc, note))
    sc, note = score_margin(b["margin_index_tail"])
    dims.append(_dim("7_margin_sentiment", sc, note))
    sc, note = score_consensus(etf_rows)
    dims.append(_dim("8_cross_etf_consensus", sc, note))

    # 权重合计（6_derivatives 无数据时权重重分配到其余维度）
    weighted, wsum = 0.0, 0.0
    for name, w, _ in DIMENSIONS:
        d = next(x for x in dims if x["dim"] == name)
        if d["score"] is None:
            continue
        weighted += d["score"] * w
        wsum += w
    overall = round(weighted / wsum, 1) if wsum else None

    hot = []
    for e in etf_rows:
        for f in e["flags"]:
            hot.append(f"[{e['name']}] {f}")

    out = {
        "meta": {
            "index_key": index_key, "generated_at": ww._now(), "source": ww.BASE_URL,
            "etf_filter": etf_filter, "series_tail": tail,
            "percentile_start": PCT_START,
            "disclaimer": "ETF份额≠国家队持仓；披露数据滞后约一季度；本输出为机械骨架分，最终判断由 agent 补充定性评语。",
        },
        "dimensions": dims,
        "overall_score": overall,
        "overall_meaning": "8维加权'国家队资金活跃度/异常度'（1-10，分高=异常活跃，需 agent 解读方向）",
        "group": group,
        "etfs": etf_rows,
        "signals_hot": hot,
        "charts": build_chart_series(b),
        "raw_extras": {
            "index_turnover_tail": b["index_turnover_tail"][-40:],
            "margin_index_tail": b["margin_index_tail"][-20:],
            "if_panel": b.get("if_panel"),
            "recent_week_meta": b["recent_week"].get("meta"),
            "recent_week_rows": b["recent_week"].get("rows"),
        },
    }

    cpath = os.path.join(ww.cache_dir(cache_dir_override), f"signals_{index_key}.json")
    with open(cpath, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    out["_saved_to"] = cpath
    return out


def build_chart_series(b, fusion_days=240, flow_days=90, mono_days=150):
    """
    从 bundle 原始数据构建 HTML 报告所需图表序列（自包含 SVG 渲染用）。
    fusion: 指数点位×组内合计前复权份额（双轴融合图）
    flow_daily: 组内日度净申赎金额（正负柱状图）
    basis / if_oi / margin: 衍生品与融资单线图序列
    """
    # 组内逐日合计份额与净申赎额
    by_date_units, by_date_flow = {}, {}
    for e in b["etfs"]:
        for r in e.get("series_tail", []):
            d = r.get("date")
            if not d:
                continue
            if r.get("qfq_total_units_yi") is not None:
                by_date_units[d] = by_date_units.get(d, 0.0) + r["qfq_total_units_yi"]
            dl, p = r.get("qfq_delta_units_yi"), (r.get("etf_qfq_avg_price_est") or r.get("etf_qfq_close"))
            if dl is not None and p:
                by_date_flow[d] = by_date_flow.get(d, 0.0) + dl * p

    idx_close = {r["date"]: r.get("close") for r in b.get("index_turnover_tail", []) if r.get("date")}

    dates_all = sorted(set(idx_close) & set(by_date_units))
    dates_all = dates_all[-fusion_days:]
    fusion = [{"date": d, "index_close": idx_close[d], "units_yi": round(by_date_units[d], 1)} for d in dates_all]

    fd = sorted(by_date_flow)[-flow_days:]
    flow_daily = [{"date": d, "flow_yi": round(by_date_flow[d], 2)} for d in fd]

    ifp = b.get("if_panel") or {}
    basis = [{"date": r["date"], "basis_rate_pct": r.get("basis_rate_pct"),
              "same_dte_pct": r.get("same_dte_percentile")}
             for r in (ifp.get("basis_tail") or [])][-mono_days:]
    if_oi = [{"date": r["date"], "open_interest_wan": r.get("open_interest_wan")}
             for r in (ifp.get("activity_tail") or [])][-mono_days:]
    margin = [{"date": r["date"],
               "index_financing_balance_yi": r.get("index_financing_balance_yi"),
               "etf_group_financing_balance_yi": r.get("etf_group_financing_balance_yi")}
              for r in b.get("margin_index_tail", [])][-mono_days:]

    return {"fusion": fusion, "flow_daily": flow_daily, "basis": basis,
            "if_oi": if_oi, "margin": margin}


def _dim(name, score, note):
    _, w, desc = next(d for d in DIMENSIONS if d[0] == name)
    return {"dim": name, "weight": w, "score": score, "script_note": note, "dimension": desc}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--index", default="hs300", help="indexKey（见 wwfetch.py keys）")
    p.add_argument("--tail", type=int, default=260, help="内部使用的历史窗口行数")
    p.add_argument("--etf", default=None, help="聚焦单只ETF（代码）")
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--cache-dir", default=None)
    args = p.parse_args()
    out = compute(args.index, tail=args.tail, etf_filter=args.etf,
                  use_cache=not args.no_cache, cache_dir_override=args.cache_dir)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
