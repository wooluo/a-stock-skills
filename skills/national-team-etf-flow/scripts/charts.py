#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
charts.py — 纯 Python 内联 SVG 图表渲染器（自包含 HTML 报告用）

零第三方依赖：所有图表渲染为内联 SVG，报告离线可看、无 CDN 请求。
视觉口径：Bloomberg Dark 终端风（与报告主题一致）。

提供:
    card_wrapper(title, subtitle, body)      卡片容器
    dual_line_chart(...)                     双轴双线图（指数×份额融合图）
    flow_bar_chart(...)                      正负柱状图（日度净申赎）
    line_chart(...)                          单线面积图（基差/融资余额）
    radar_chart(...)                         雷达图（8维骨架分）
    score_ring(...)                          环形总分
"""

from html import escape

# 主题色（与报告 CSS 变量保持一致）
C = {
    "cyan": "#22d3ee", "gold": "#facc15", "pink": "#f472b6",
    "bull": "#34d399", "bear": "#f87171", "indigo": "#818cf8",
    "grid": "#30363d", "axis": "#484f58", "text": "#8b949e", "text_hi": "#c9d1d9",
}


def _fmt(v):
    if v is None:
        return "—"
    if abs(v) >= 1000:
        return f"{v/1000:.1f}k"
    if abs(v) >= 10:
        return f"{v:.0f}"
    return f"{v:.2f}"


def _nice_ticks(lo, hi, n=4):
    """取 n 个好看的刻度值。"""
    if lo is None or hi is None or lo == hi:
        return [lo]
    span = hi - lo
    step = span / n
    mag = 10 ** int(f"{span:.5e}".split("e")[1]) if span else 1
    import math
    # 1/2/5 × 10^k 取整
    for m in (1, 2, 2.5, 5, 10):
        s = m * mag
        if span / s <= n + 1:
            step = s
            break
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while t <= hi + step * 0.01:
        if t >= lo - step * 0.01:
            ticks.append(round(t, 6))
        t += step
    return ticks


def _thin(idx_all, n):
    """从索引列表里均匀挑 n 个做x轴标签。"""
    if len(idx_all) <= n:
        return idx_all
    step = len(idx_all) / n
    return [idx_all[min(int(i * step), len(idx_all) - 1)] for i in range(n)]


def _clean(seq):
    return [(i, v) for i, v in seq if v is not None]


def _polyline(pts):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def card(title, subtitle, body, extra_cls=""):
    sub = f'<div class="card-sub">{escape(subtitle)}</div>' if subtitle else ""
    return (f'<div class="card {extra_cls}"><div class="card-title">{escape(title)}</div>'
            f"{sub}{body}</div>")


def dual_line_chart(dates, left, right, left_label, right_label,
                    left_color=None, right_color=None, w=860, h=340):
    """双轴双线图。dates: [str], left/right: [float|None]。"""
    left_color = left_color or C["gold"]
    right_color = right_color or C["cyan"]
    ml, mr, mt, mb = 56, 62, 16, 34  # margins
    pw, ph = w - ml - mr, h - mt - mb
    n = len(dates)
    if n < 2:
        return card(left_label, "数据不足", '<div class="empty">⚠️ 数据不足</div>')

    def scale(vals):
        vs = [v for v in vals if v is not None]
        if not vs:
            return None, None
        lo, hi = min(vs), max(vs)
        pad = (hi - lo) * 0.06 or abs(hi) * 0.05 or 1
        return lo - pad, hi + pad

    llo, lhi = scale(left)
    rlo, rhi = scale(right)
    if llo is None or rlo is None:
        return card("融合图", "数据不足", '<div class="empty">⚠️ 数据不足</div>')

    def X(i):
        return ml + pw * i / (n - 1)

    def YL(v):
        return mt + ph * (1 - (v - llo) / (lhi - llo))

    def YR(v):
        return mt + ph * (1 - (v - rlo) / (rhi - rlo))

    svg = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']

    # 网格 + 左右刻度
    for t in _nice_ticks(llo, lhi, 4):
        y = YL(t)
        svg.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="{C["grid"]}" stroke-width="1"/>')
        svg.append(f'<text x="{ml-6}" y="{y+3.5:.1f}" fill="{C["text"]}" font-size="10" text-anchor="end">{_fmt(t)}</text>')
    for t in _nice_ticks(rlo, rhi, 4):
        svg.append(f'<text x="{ml+pw+6}" y="{YR(t)+3.5:.1f}" fill="{C["text"]}" font-size="10">{_fmt(t)}</text>')

    # x轴日期
    for i in _thin(list(range(n)), 6):
        svg.append(f'<text x="{X(i):.1f}" y="{h-10}" fill="{C["text"]}" font-size="10" text-anchor="middle">{dates[i][5:]}</text>')

    # 左线（面积渐变）
    lpts = [(X(i), YL(v)) for i, v in _clean(enumerate(left))]
    if len(lpts) > 1:
        svg.append(f'''<defs><linearGradient id="gl" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="{left_color}" stop-opacity=".25"/><stop offset="100%" stop-color="{left_color}" stop-opacity="0"/></linearGradient></defs>''')
        svg.append(f'<polygon points="{_polyline(lpts)} {lpts[-1][0]:.1f},{mt+ph} {lpts[0][0]:.1f},{mt+ph}" fill="url(#gl)"/>')
        svg.append(f'<polyline points="{_polyline(lpts)}" fill="none" stroke="{left_color}" stroke-width="2"/>')
    # 右线
    rpts = [(X(i), YR(v)) for i, v in _clean(enumerate(right))]
    if len(rpts) > 1:
        svg.append(f'<polyline points="{_polyline(rpts)}" fill="none" stroke="{right_color}" stroke-width="1.6" stroke-dasharray="0"/>')

    # 末端点+数值标签
    for pts, color, lab in ((lpts, left_color, left_label), (rpts, right_color, right_label)):
        if pts:
            x, y = pts[-1]
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>')
    svg.append(f'<text x="{ml}" y="12" fill="{left_color}" font-size="11">■ {escape(left_label)}</text>')
    svg.append(f'<text x="{ml+pw}" y="12" fill="{right_color}" font-size="11" text-anchor="end">■ {escape(right_label)}</text>')
    svg.append("</svg>")
    return "".join(svg)


def flow_bar_chart(dates, vals, w=860, h=260):
    """正负柱状图（红=净赎回，绿=净申购）。"""
    ml, mr, mt, mb = 56, 16, 16, 34
    pw, ph = w - ml - mr, h - mt - mb
    pairs = _clean(enumerate(vals))
    if not pairs:
        return '<div class="empty">⚠️ 数据不足</div>'
    n = len(dates)
    vs = [v for _, v in pairs]
    vmax = max(max(vs), 0)
    vmin = min(min(vs), 0)
    zero = mt + ph * vmax / (vmax - vmin)

    svg = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    for t in _nice_ticks(vmin, vmax, 4):
        y = mt + ph * (1 - (t - vmin) / (vmax - vmin))
        svg.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="{C["grid"]}" stroke-width="1"/>')
        svg.append(f'<text x="{ml-6}" y="{y+3.5:.1f}" fill="{C["text"]}" font-size="10" text-anchor="end">{_fmt(t)}</text>')
    bw = max(1.5, pw / n * 0.62)
    for i, v in pairs:
        x = ml + pw * i / max(n - 1, 1)
        y = zero if v >= 0 else mt + ph * (1 - (v - vmin) / (vmax - vmin))
        hh = abs(zero - y)
        color = C["bull"] if v >= 0 else C["bear"]
        svg.append(f'<rect x="{x-bw/2:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{max(hh,0.5):.1f}" fill="{color}" opacity=".85"><title>{dates[i]}: {v:+.1f} 亿</title></rect>')
    svg.append(f'<line x1="{ml}" y1="{zero:.1f}" x2="{ml+pw}" y2="{zero:.1f}" stroke="{C["axis"]}" stroke-width="1"/>')
    for i in _thin(list(range(n)), 6):
        svg.append(f'<text x="{ml + pw*i/max(n-1,1):.1f}" y="{h-10}" fill="{C["text"]}" font-size="10" text-anchor="middle">{dates[i][5:]}</text>')
    svg.append("</svg>")
    return "".join(svg)


def line_chart(dates, vals, color=None, unit="", w=860, h=240):
    """单线面积图（基差率/融资余额等）。"""
    color = color or C["indigo"]
    ml, mr, mt, mb = 56, 16, 16, 34
    pw, ph = w - ml - mr, h - mt - mb
    pts_raw = _clean(enumerate(vals))
    if len(pts_raw) < 2:
        return '<div class="empty">⚠️ 数据不足</div>'
    n = len(dates)
    vs = [v for _, v in pts_raw]
    lo, hi = min(vs), max(vs)
    pad = (hi - lo) * 0.1 or abs(hi) * 0.05 or 1
    lo, hi = lo - pad, hi + pad

    def X(i):
        return ml + pw * i / (n - 1)

    def Y(v):
        return mt + ph * (1 - (v - lo) / (hi - lo))

    svg = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    gid = f"g{abs(hash((unit, color))) % 99999}"
    svg.append(f'''<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{color}" stop-opacity=".28"/><stop offset="100%" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>''')
    for t in _nice_ticks(lo, hi, 4):
        y = Y(t)
        svg.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="{C["grid"]}" stroke-width="1"/>')
        svg.append(f'<text x="{ml-6}" y="{y+3.5:.1f}" fill="{C["text"]}" font-size="10" text-anchor="end">{_fmt(t)}</text>')
    pts = [(X(i), Y(v)) for i, v in pts_raw]
    svg.append(f'<polygon points="{_polyline(pts)} {pts[-1][0]:.1f},{mt+ph} {pts[0][0]:.1f},{mt+ph}" fill="url(#{gid})"/>')
    svg.append(f'<polyline points="{_polyline(pts)}" fill="none" stroke="{color}" stroke-width="2"/>')
    for i, v in pts_raw[-1:]:
        svg.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3" fill="{color}"/>')
        svg.append(f'<text x="{X(i)-6:.1f}" y="{Y(v)-8:.1f}" fill="{color}" font-size="11" text-anchor="end">{v:+.2f}{unit} · {dates[i][5:]}</text>')
    for i in _thin(list(range(n)), 6):
        svg.append(f'<text x="{X(i):.1f}" y="{h-10}" fill="{C["text"]}" font-size="10" text-anchor="middle">{dates[i][5:]}</text>')
    svg.append("</svg>")
    return "".join(svg)


def radar_chart(labels, values, w=380, h=380):
    """雷达图。labels: [str], values: [0-10|None]。"""
    cx, cy, r = w / 2, h / 2 + 6, min(w, h) / 2 - 52
    import math
    n = len(labels)
    if n < 3:
        return '<div class="empty">⚠️ 数据不足</div>'
    vals = [v if v is not None else 0 for v in values]

    def pt(i, ratio):
        a = -math.pi / 2 + 2 * math.pi * i / n
        return cx + r * ratio * math.cos(a), cy + r * ratio * math.sin(a)

    svg = [f'<svg viewBox="0 0 {w} {h}" class="chart radar" role="img">']
    for g in (0.25, 0.5, 0.75, 1.0):
        ring = _polyline([pt(i, g) for i in range(n)] + [pt(0, g)])
        svg.append(f'<polygon points="{ring}" fill="none" stroke="{C["grid"]}" stroke-width="1"/>')
    shape = []
    for i, v in enumerate(vals):
        x, y = pt(i, min(v, 10) / 10)
        shape.append((x, y))
        lx, ly = pt(i, 1.22)
        anch = "middle" if abs(lx - cx) < 20 else ("start" if lx > cx else "end")
        svg.append(f'<line x1="{cx}" y1="{cy}" x2="{pt(i,1)[0]:.1f}" y2="{pt(i,1)[1]:.1f}" stroke="{C["grid"]}" stroke-width="1"/>')
        vtxt = f"{v:.0f}" if v is not None else "—"
        svg.append(f'<text x="{lx:.1f}" y="{ly:.1f}" fill="{C["text"]}" font-size="10" text-anchor="{anch}">{escape(labels[i])}</text>')
        svg.append(f'<text x="{lx:.1f}" y="{ly+12:.1f}" fill="{C["text_hi"]}" font-size="10" text-anchor="{anch}" font-weight="600">{vtxt}</text>')
    svg.append(f'<polygon points="{_polyline(shape)}" fill="{C["cyan"]}" fill-opacity=".18" stroke="{C["cyan"]}" stroke-width="2"/>')
    for x, y in shape:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{C["cyan"]}"/>')
    svg.append("</svg>")
    return "".join(svg)


def score_ring(score, max_score=10, size=150, label="综合活跃度"):
    """环形总分。"""
    if score is None:
        return '<div class="ring-na">—</div>'
    import math
    r = size / 2 - 12
    circ = 2 * math.pi * r
    frac = max(0.0, min(score / max_score, 1.0))
    color = C["bull"] if score >= 7 else C["gold"] if score >= 5 else C["axis"]
    svg = f'''<svg viewBox="0 0 {size} {size}" class="ring" role="img">
    <circle cx="{size/2}" cy="{size/2}" r="{r}" fill="none" stroke="{C['grid']}" stroke-width="10"/>
    <circle cx="{size/2}" cy="{size/2}" r="{r}" fill="none" stroke="{color}" stroke-width="10"
      stroke-linecap="round" stroke-dasharray="{circ*frac:.1f} {circ:.1f}" transform="rotate(-90 {size/2} {size/2})"/>
    <text x="50%" y="47%" text-anchor="middle" fill="{C['text_hi']}" font-size="30" font-weight="700">{score}</text>
    <text x="50%" y="62%" text-anchor="middle" fill="{C['text']}" font-size="11">/ {max_score} {escape(label)}</text>
    </svg>'''
    return svg
