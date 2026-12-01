#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_forecast.py — K线情景推演图生成器（skill 通用版）

输入一份 JSON（历史真实K线 + 三情景锚点 + 关键位 + 催化剂），输出自包含 HTML
（内联 SVG：真实蜡烛图 + 情景概率路径 + 概率锥 + 催化剂时间轴 + 概率表）。

校验门控（不通过则报错退出）:
  - anchors 首点价格必须等于最后一根K线收盘价（现价锚定）
  - 各情景概率之和必须 = 100
  - candles 的 H/L 包络必须覆盖 O/C
  - 概率锥/蜡烛超出自适应量程时自动扩展

CLI:
    python3 gen_forecast.py --input case.json --out report.html [--open]
输入契约详见 references/example-zjinnolight.json（完整真实案例）。
"""

import argparse
import json
import math
import os
import sys
import webbrowser

UP, DOWN = "#ef4444", "#22c55e"          # A股配色：红涨绿跌
GRID, AXIS_TXT = "#1c2128", "#6e7681"


def _ma(closes, n):
    out = []
    for i in range(len(closes)):
        out.append(None if i + 1 < n else sum(closes[i + 1 - n:i + 1]) / n)
    return out


def _smooth(anchors, n=60):
    """锚点余弦插值平滑。anchors: [(t,price)...] t∈[0,1]"""
    out = []
    for (t0, p0), (t1, p1) in zip(anchors, anchors[1:]):
        for k in range(n):
            u = k / n
            s = (1 - math.cos(u * math.pi)) / 2
            out.append((t0 + (t1 - t0) * u, p0 + (p1 - p0) * s))
    out.append(anchors[-1])
    return out


def _nice_step(span):
    for s in (25, 50, 100, 200, 500):
        if span / s <= 8:
            return s
    return 1000


def load_case(path):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    K = c["candles"]
    errs = []
    # 蜡烛合法性
    for d, o, h, l, cl in K:
        if not (l <= max(o, cl) and h >= min(o, cl)):
            errs.append(f"蜡烛 {d} H/L 未包络 O/C")
    # 现价锚定
    cur = K[-1][4]
    for sc in c["scenarios"]:
        if abs(sc["anchors"][0][1] - cur) > 1e-6:
            errs.append(f"情景「{sc['name']}」首锚点 {sc['anchors'][0][1]} ≠ 现价收盘 {cur}")
    # 概率合计
    total = 0
    for sc in c["scenarios"]:
        try:
            total += int(str(sc["prob"]).rstrip("%"))
        except ValueError:
            errs.append(f"概率格式非法: {sc['prob']}")
    if total != 100:
        errs.append(f"概率合计 {total}% ≠ 100%")
    if errs:
        raise SystemExit("❌ 输入校验失败:\n  - " + "\n  - ".join(errs))
    # 概率锥参数默认
    for sc in c["scenarios"]:
        sc.setdefault("cone", [25, 115])   # [起点半宽, 终点半宽]
    return c


def render(case):
    K = case["candles"]
    F = int(case.get("future_days", 125))
    ngrid = len(K) - 1 + F
    W, H = 1180, 620
    ML, MR, MT, MB = 58, 210, 26, 44
    cur = K[-1][4]

    # ---- 自适应 Y 量程 ----
    lo, hi = min(k[3] for k in K), max(k[2] for k in K)
    for sc in case["scenarios"]:
        path = _smooth([(t, p) for t, p in sc["anchors"]])
        w0, w1 = sc["cone"]
        for t, p in path:
            w = w0 + (w1 - w0) * t
            lo, hi = min(lo, p - w), max(hi, p + w)
    pad = (hi - lo) * 0.05
    ylo, yhi = case.get("y_range") or (math.floor((lo - pad) / 50) * 50, math.ceil((hi + pad) / 50) * 50)
    step = _nice_step(yhi - ylo)

    def X(i): return ML + (W - ML - MR) * i / ngrid
    def Y(p): return MT + (H - MT - MB) * (1 - (p - ylo) / (yhi - ylo))

    S = [f'<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto" role="img" xmlns="http://www.w3.org/2000/svg">',
         f'<rect x="{ML}" y="{MT}" width="{W-ML-MR}" height="{H-MT-MB}" fill="#0f141b"/>']
    p = math.floor(ylo / step) * step
    while p <= yhi:
        y = Y(p)
        S.append(f'<line x1="{ML}" y1="{y:.1f}" x2="{W-MR}" y2="{y:.1f}" stroke="{GRID}"/>')
        S.append(f'<text x="{ML-6}" y="{y+3.5:.1f}" fill="{AXIS_TXT}" font-size="11" text-anchor="end" font-family="ui-monospace">{p:g}</text>')
        p += step

    # ---- 月份网格：历史取每月首根K线，未来每21个交易日 ----
    marks, seen = [], set()
    for i, k in enumerate(K):
        ym = k[0][:7]
        if ym not in seen:
            seen.add(ym)
            marks.append((f"{int(k[0][5:7])}月", i))
    last_m = int(K[-1][0][5:7])
    for k in range(1, 7):
        m = (last_m - 1 + k) % 12 + 1
        marks.append((f"{m}月", min(len(K) - 1 + k * 21, ngrid)))
    for name, i in marks:
        x = X(i)
        S.append(f'<line x1="{x:.1f}" y1="{MT}" x2="{x:.1f}" y2="{H-MB}" stroke="#161b22"/>')
        S.append(f'<text x="{x:.1f}" y="{H-14}" fill="{AXIS_TXT}" font-size="11" text-anchor="middle">{name}</text>')

    # ---- 关键价位线 ----
    for lv in case.get("levels", []):
        y = Y(lv["price"])
        S.append(f'<line x1="{ML}" y1="{y:.1f}" x2="{W-MR}" y2="{y:.1f}" stroke="{lv.get("color","#facc15")}" stroke-dasharray="{lv.get("dash","2 4")}" opacity=".5"/>')
        S.append(f'<text x="{W-MR-4}" y="{y-4:.1f}" fill="{lv.get("color","#facc15")}" font-size="11" text-anchor="end">{lv["label"]}</text>')

    # ---- 今天分界 ----
    xt = X(len(K) - 1)
    S.append(f'<line x1="{xt:.1f}" y1="{MT}" x2="{xt:.1f}" y2="{H-MB}" stroke="#484f58" stroke-dasharray="4 3"/>')
    S.append(f'<text x="{xt+5:.1f}" y="{MT+12:.1f}" fill="#8b949e" font-size="11">今天 {cur:g}</text>')

    # ---- 情景锥 + 路径 ----
    for sc in case["scenarios"]:
        path = _smooth([(t, p) for t, p in sc["anchors"]])
        w0, w1 = sc["cone"]
        up, dn = [], []
        for t, pr in path:
            w = w0 + (w1 - w0) * t
            i = (len(K) - 1) + t * F
            up.append((X(i), Y(pr + w)))
            dn.append((X(i), Y(pr - w)))
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in up) + " " + " ".join(f"{x:.1f},{y:.1f}" for x, y in reversed(dn))
        S.append(f'<polygon points="{poly}" fill="{sc["color"]}" opacity=".10"/>')
        pts = " ".join(f"{X((len(K)-1)+t*F):.1f},{Y(pr):.1f}" for t, pr in path)
        S.append(f'<polyline points="{pts}" fill="none" stroke="{sc["color"]}" stroke-width="2.4"/>')
        ex, ey = X(ngrid), Y(path[-1][1])
        S.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="4" fill="{sc["color"]}"/>')
        S.append(f'<text x="{ex+8:.1f}" y="{ey-6:.1f}" fill="{sc["color"]}" font-size="14" font-weight="700">{sc["name"]} {sc["prob"]}</text>')
        S.append(f'<text x="{ex+8:.1f}" y="{ey+11:.1f}" fill="{sc["color"]}" font-size="11" opacity=".8">{sc["band"]}</text>')

    # ---- 催化剂 ----
    for t, lab in case.get("catalysts", []):
        x = X((len(K) - 1) + t * F)
        S.append(f'<line x1="{x:.1f}" y1="{MT}" x2="{x:.1f}" y2="{H-MB}" stroke="#30363d" stroke-dasharray="3 3"/>')
        for j, line in enumerate(lab.split("\n")):
            S.append(f'<text x="{x+4:.1f}" y="{H-30+j*13:.1f}" fill="#8b949e" font-size="10.5">{line}</text>')

    # ---- 蜡烛 ----
    cw = max(2.2, (W - ML - MR) / ngrid * 0.62)
    for i, (d, o, h, l, cl) in enumerate(K):
        x = X(i)
        col = UP if cl >= o else DOWN
        S.append(f'<line x1="{x:.1f}" y1="{Y(h):.1f}" x2="{x:.1f}" y2="{Y(l):.1f}" stroke="{col}" stroke-width="1"/>')
        yo, yc = Y(max(o, cl)), Y(min(o, cl))
        S.append(f'<rect x="{x-cw/2:.1f}" y="{yo:.1f}" width="{cw:.1f}" height="{max(yc-yo,1):.1f}" fill="{col}">'
                 f'<title>{d}  O:{o:g} H:{h:g} L:{l:g} C:{cl:g}</title></rect>')

    # ---- 均线 ----
    full = list(case.get("ma_extra_closes", [])) + [k[4] for k in K]
    off = len(case.get("ma_extra_closes", []))
    lines = []
    for n, color, dash, tag in ((20, "#818cf8", "0", "MA20"), (60, "#f0f6fc", "5 4", "MA60")):
        s = _ma(full, n)[off:]
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s) if v is not None)
        if pts:
            S.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.3" stroke-dasharray="{dash}" opacity=".85"/>')
            last = next(v for v in reversed(s) if v is not None)
            lines.append(f'<text x="{X(len(K)-1)-4:.1f}" y="{Y(last)-5:.1f}" fill="{color}" font-size="10.5" text-anchor="end">{tag} {last:.0f}</text>')
    S += lines
    S.append('</svg>')

    # ---- 概率表 ----
    rows = "".join(
        f'<tr><td style="color:{sc["color"]};font-weight:700">{sc["name"]}</td><td class="mono">{sc["prob"]}</td>'
        f'<td class="mono">{sc["band"]}</td><td>{sc["cond"]}</td></tr>' for sc in case["scenarios"])
    m = case["meta"]
    notes = "".join(f'<li>{n}</li>' for n in m.get("notes", []))
    return f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{m["name"]} · K线情景推演（概率路径）</title>
<style>
body{{background:#0a0e14;color:#c9d1d9;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;padding:28px 20px 60px}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:20px;color:#f0f6fc}} h1 span{{color:#22d3ee}}
.meta{{font-size:12.5px;color:#8b949e;margin:6px 0 14px}}
.card{{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:16px 18px;margin-top:14px}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin-top:6px}}
th{{color:#6e7681;text-align:left;font-weight:500;padding:7px 8px;border-bottom:1px solid #30363d}}
td{{padding:8px;border-bottom:1px solid #1c2128}} td.mono{{font-family:ui-monospace,monospace}}
.note{{font-size:12px;color:#facc15;background:rgba(250,204,21,.08);border:1px solid rgba(250,204,21,.25);border-radius:8px;padding:8px 12px;margin-top:14px}}
.disc{{font-size:11.5px;color:#6e7681;margin-top:12px}} li{{margin:4px 0;font-size:12.5px;color:#8b949e}}
</style></head><body><div class="wrap">
<h1>{m["name"]} <span>{m["symbol"]}</span> · K线情景推演图</h1>
<div class="meta">{m.get("history_label","历史K线：真实行情")}（{m.get("adjust","前复权")}，红涨绿跌）｜ 未来路径：{m.get("future_label","未来约6个月三情景主观假设")} ｜ 现价 {cur:g}（{K[-1][0]}收盘）</div>
<div class="card">{"".join(S)}</div>
<div class="card"><b style="color:#f0f6fc">情景概率与触发条件</b>
<table><tr><th>情景</th><th>概率(主观)</th><th>区间/中枢</th><th>触发条件</th></tr>{rows}</table>
<ul style="margin-top:10px;list-style:none">{notes}</ul></div>
<div class="note">⚠️ 方法论边界：未来路径为情景示意（scenario fan chart），不是价格预测；锚点价位须可追溯至分析结论（估值区间/前高前低/均线）。概率为主观权重，随基本面事件动态修正。</div>
<div class="disc">数据源：{m.get("data_source","行情接口")} · 生成于 {m.get("generated","")} · 不构成投资建议</div>
</div></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="案例 JSON 路径")
    ap.add_argument("--out", required=True, help="输出 HTML 路径")
    ap.add_argument("--open", action="store_true", help="生成后用浏览器打开")
    a = ap.parse_args()
    case = load_case(a.input)
    html = render(case)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(html)
    n = len(case["candles"])
    cur = case["candles"][-1][4]
    full = list(case.get("ma_extra_closes", [])) + [k[4] for k in case["candles"]]
    ma60 = _ma(full, 60)[-1]
    ma20 = _ma(full, 20)[-1]
    print(f"[ok] {a.out}  ({os.path.getsize(a.out)/1024:.0f} KB)  K线{n}根  现价{cur:g}")
    print(f"     MA20={ma20:.1f}  MA60={ma60 if ma60 else float('nan'):.1f}")
    if a.open:
        webbrowser.open("file://" + os.path.abspath(a.out))


if __name__ == "__main__":
    main()
