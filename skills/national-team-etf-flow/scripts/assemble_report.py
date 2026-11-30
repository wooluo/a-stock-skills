#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
assemble_report.py — 国家队ETF资金动态 · 报告组装层（Stage 2）

闭环机制（继承 UZI-Skill v2.2）:
  agent 分析环节把定性判断写入 agent_analysis.json（不要直接改 signals JSON！），
  本脚本在组装时自动合并:
    dim_commentary       → 覆盖各维度的机械注解（无评语的维度标记 ⚠️ 未分析）
    panel                → 评委团审判席
    great_divide         → 多空大分歧（punchline + 辩论轮次）
    narrative_override   → 核心结论 / 情景推演 / 风险
    agent_reviewed=true  → 报告头标记"agent 已复核"

CLI:
    python3 assemble_report.py --index hs300 [--signals <path>] [--agent <path>]
                               [--html] [--out reports/]
默认在 .cache/ww/ 找 signals_{index}.json 与 agent_analysis_{index}.json。
"""

import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 支持 python3 -I 隔离运行

import wwfetch as ww

DISCLAIMER = (
    "> ⚠️ 免责声明：本报告由 AI 基于 wangwang-etf.com 公开数据自动生成，"
    "ETF 份额变动仅为「国家队」(中央汇金/证金及关联方) 行为的代理指标，不等同于实际持仓；"
    "披露口径数据滞后约一个季度。所有内容仅供研究参考，不构成任何投资建议。"
)


def load_json(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return None


def find_signals(index, override):
    if override:
        return load_json(override)
    return load_json(os.path.join(ww.cache_dir(None), f"signals_{index}.json"))


def find_agent(index, override):
    if override:
        return load_json(override)
    for name in (f"agent_analysis_{index}.json", "agent_analysis.json"):
        p = os.path.join(ww.cache_dir(None), name)
        if os.path.exists(p):
            return load_json(p)
    return None


# ---------------- Markdown 组装 ----------------

def build_md(signals, agent):
    s = signals
    meta = s["meta"]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    reviewed = bool(agent and agent.get("agent_reviewed"))
    title_suffix = f"（聚焦 {meta['etf_filter']}）" if meta.get("etf_filter") else ""

    L = []
    L.append(f"# 国家队ETF资金动态 · 深度分析报告{title_suffix}")
    L.append("")
    L.append(f"**指数组**: `{meta['index_key']}`　|　**生成时间**: {now}　|　"
             f"**数据源**: wangwang-etf.com　|　"
             f"**复核状态**: {'✅ agent 已复核' if reviewed else '⚠️ 仅有骨架分，未经 agent 复核'}")
    L.append("")
    L.append(DISCLAIMER)
    L.append("")

    # ---- 1. 信号仪表盘 ----
    L.append("## 一、信号仪表盘")
    L.append("")
    L.append(f"**综合活跃度评分: {s.get('overall_score')}/10** —— {s.get('overall_meaning')}")
    L.append("")
    L.append("| 维度 | 权重 | 骨架分 | 定性评语（agent） |")
    L.append("|---|---|---|---|")
    commentary = (agent or {}).get("dim_commentary", {})
    for d in s["dimensions"]:
        cm = commentary.get(d["dim"], "")
        mark = cm if cm else "⚠️ *未分析*"
        score = "—" if d.get("score") is None else f"{d['score']}"
        L.append(f"| {d['dim']} | {int(d['weight']*100)}% | {score} | {mark} |")
    L.append("")
    if commentary:
        missing = [d["dim"] for d in s["dimensions"] if not commentary.get(d["dim"])]
        if missing:
            L.append(f"> ⚠️ 以下维度缺少定性评语（脚注仅是数字）：{', '.join(missing)}")
            L.append("")
    if s.get("signals_hot"):
        L.append("**实时异动信号**：")
        L.append("")
        for h in s["signals_hot"]:
            L.append(f"- 🚨 {h}")
        L.append("")

    # ---- 2. 组级汇总 ----
    g = s.get("group", {})
    L.append("## 二、组级资金汇总")
    L.append("")
    L.append(f"- 组内ETF合计份额规模: **{g.get('units_total_yi')} 亿份**")
    L.append(f"- 近5日估算净申赎金额: **{g.get('flow_amount_5d_yi')} 亿元**")
    L.append(f"- 近20日估算净申赎金额: **{g.get('flow_amount_20d_yi')} 亿元**")
    L.append("")
    L.append("> 口径注：净申赎金额 = 前复权份额日变动 × 当日前复权收盘价（站内同口径估算）。")
    L.append("")

    # ---- 3. 汇金披露持仓追踪 ----
    L.append("## 三、汇金+证金披露持仓追踪（季度）")
    L.append("")
    L.append("| ETF | 披告期 | 合计占比% | 持有市值(亿) | 市值变动(亿) |")
    L.append("|---|---|---|---|---|")
    for e in s["etfs"]:
        for d in e.get("disclosures", []):
            L.append(f"| {e['name']} | {d.get('report_date')} | {d.get('combined_ratio_pct')} | "
                     f"{d.get('combined_value_yi')} | {d.get('value_delta_yi', '—')} |")
    L.append("")
    L.append("> 汇金/证金仅在定期报告披露，此处为最新可得披露截面；注意数据滞后。")
    L.append("")

    # ---- 4. 份额与净申赎 ----
    L.append("## 四、份额与净申赎动态")
    L.append("")
    L.append("| ETF | 最新份额(亿) | 5日净申赎(亿份) | 5日净申赎额(亿) | 20日净申赎额(亿) | "
             "单日异动分位 | 连续方向 |")
    L.append("|---|---|---|---|---|---|---|")
    for e in s["etfs"]:
        streak = ""
        if e.get("flow_streak_days"):
            arrow = "申" if e.get("flow_streak_sign", 0) > 0 else "赎"
            streak = f"连{e['flow_streak_days']}日净{arrow}"
        L.append(f"| {e['name']} | {e.get('units_latest_yi')} | {e.get('delta_units_5d_yi')} | "
                 f"{e.get('flow_amount_5d_yi')} | {e.get('flow_amount_20d_yi')} | "
                 f"{e.get('max_single_day_flow_pct') or '—'} | {streak or '—'} |")
    L.append("")

    # ---- 5. IF 衍生品面板 ----
    ifp = (s.get("raw_extras") or {}).get("if_panel")
    if ifp:
        L.append("## 五、IF 衍生品面板（沪深300股指期货）")
        L.append("")
        basis = (ifp.get("basis_tail") or [])
        act = (ifp.get("activity_tail") or [])
        mem = (ifp.get("members_tail") or [])
        if basis:
            b = basis[-1]
            L.append(f"- **近月合约**: {b.get('contract')}（{b.get('expiry')} 到期，DTE {b.get('dte')}）")
            L.append(f"- **基差率**: {b.get('basis_rate_pct'):+.2f}%"
                     f"（现货 {b.get('spot_close')} / 期货 {b.get('futures_close')}），"
                     f"同DTE历史分位 **{b.get('same_dte_percentile')}%**")
        if act:
            a = act[-1]
            L.append(f"- **IF活跃度**: 成交额 {a.get('turnover_yi')} 亿 / 成交量 {a.get('volume_wan')} 万手 / "
                     f"持仓量 {a.get('open_interest_wan')} 万手")
        if mem:
            m = mem[-1]
            lw, sw = m.get("top20_long_wan"), m.get("top20_short_wan")
            if lw and sw:
                L.append(f"- **前20会员**: 多头 {lw} 万手 / 空头 {sw} 万手（多空比 {lw/sw:.2f}）")
        L.append("")
        L.append("> 前20会员多空两榜来自中金所持仓排名披露，榜单成员不同，不等于全市场持仓。"
                 "基差升水分位极高通常反映多头情绪拥挤或套保盘不足。")
        L.append("")

    # ---- 6. 融资余额 ----
    mt = (s.get("raw_extras") or {}).get("margin_index_tail") or []
    if mt:
        L.append("## 六、融资余额（杠杆资金）")
        L.append("")
        mkey = next((k for k in ("etf_group_financing_balance_yi", "financing_balance_yi")
                     if mt[-1].get(k) is not None), None)
        first, last = mt[0], mt[-1]
        if mkey:
            fb0, fb1 = first.get(mkey), last.get(mkey)
            label = "ETF组融资余额" if mkey.startswith("etf_group") else "融资余额"
            L.append(f"- 区间 {first.get('date')} → {last.get('date')}：{label} "
                     f"{fb0:.1f} → **{fb1:.1f} 亿**（{fb1-fb0:+.1f} 亿）")
        ikey0, ikey1 = first.get("index_financing_balance_yi"), last.get("index_financing_balance_yi")
        if ikey0 is not None and ikey1 is not None:
            L.append(f"- 指数成分股融资余额: {ikey0:.0f} → **{ikey1:.0f} 亿**（{ikey1-ikey0:+.0f} 亿）"
                     f"（大盘杠杆情绪参照）")
        L.append("")

    # ---- 7. 评委团 ----
    panel = (agent or {}).get("panel") or []
    if panel:
        L.append("## 七、评委团审判席")
        L.append("")
        L.append("| 评委 | 立场结论 | 打分 | 观点 |")
        L.append("|---|---|---|---|")
        for p in panel:
            L.append(f"| **{p.get('persona')}** | {p.get('verdict')} | {p.get('score')} | {p.get('comment')} |")
        L.append("")
        consensus = (agent or {}).get("panel_consensus")
        if consensus:
            L.append(f"**评委团共识**: {consensus}")
            L.append("")

    # ---- 8. Great Divide ----
    gd = (agent or {}).get("great_divide") or {}
    if gd:
        L.append("## 八、多空大分歧 · Great Divide")
        L.append("")
        if gd.get("punchline"):
            L.append(f"> 💥 **一句话分歧**: {gd['punchline']}")
            L.append("")
        if gd.get("bull_label") and gd.get("bear_label"):
            L.append(f"**多方立场（{gd['bull_label']}）** vs **空方立场（{gd['bear_label']}）**")
            L.append("")
        for i, r in enumerate(gd.get("rounds", []), 1):
            L.append(f"**第 {i} 轮**")
            L.append(f"- 🐂 多方: {r.get('bull_say')}")
            L.append(f"- 🐻 空方: {r.get('bear_say')}")
            L.append("")

    # ---- 9. 核心结论 ----
    nov = ((agent or {}).get("narrative_override") or {})
    L.append("## 九、核心结论")
    L.append("")
    core = nov.get("core_conclusion")
    if core:
        if isinstance(core, list):
            for c in core:
                L.append(f"- {c}")
        else:
            L.append(core)
    else:
        L.append("⚠️ 未经 agent 叙事合成 —— 仅有骨架分，请先完成分析环节再出正式报告。")
    L.append("")

    # ---- 10. 情景推演 ----
    scen = nov.get("scenarios") or {}
    if scen:
        L.append("## 十、情景推演")
        L.append("")
        for k, v in scen.items():
            label = {"bull": "乐观情景 🐂", "base": "基准情景 ⚖️", "bear": "谨慎情景 🐻"}.get(k, k)
            L.append(f"**{label}**: {v}")
            L.append("")

    # ---- 11. 风险 ----
    risks = nov.get("risks") or []
    if risks:
        L.append("## 十一、风险与方法论提示")
        L.append("")
        for r in risks:
            L.append(f"- {r}")
        L.append("")

    # ---- 附注 ----
    L.append("## 附：数据与方法")
    L.append("")
    L.append("- 数据源: [wangwang-etf.com](https://wangwang-etf.com)（公开数据聚合，非官方口径）")
    L.append("- 份额为前复权口径（剔除分红/拆分影响）；净申赎金额为估算值")
    L.append("- 分位基准: 各标的自身 2024-01-01 以来的历史分布")
    L.append("- 骨架分由脚本机械计算；定性评语、评委团、Great Divide 由 AI agent 生成")
    L.append(f"- 原始信号: `{s.get('_saved_to', '.cache/ww/')}`")
    L.append("")
    return "\n".join(L)


# ---------------- 极简自包含 HTML ----------------

def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def build_html(md_text, signals, agent):
    reviewed = bool(agent and agent.get("agent_reviewed"))
    score = signals.get("overall_score")
    badge = "#22c55e" if (score or 0) >= 7 else "#f59e0b" if (score or 0) >= 5 else "#64748b"
    body_lines = []
    for line in md_text.splitlines():
        t = _esc(line)
        if line.startswith("# "):
            body_lines.append(f"<h1>{t[2:]}</h1>")
        elif line.startswith("## "):
            body_lines.append(f"<h2>{t[3:]}</h2>")
        elif line.startswith("- "):
            body_lines.append(f"<li>{t[2:]}</li>")
        elif line.startswith("|"):
            body_lines.append(f'<div class="tr">{t}</div>')
        elif line.startswith("> "):
            body_lines.append(f"<blockquote>{t[2:]}</blockquote>")
        elif line.strip():
            body_lines.append(f"<p>{t}</p>")
    html = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>国家队ETF资金动态 · {signals['meta']['index_key']}</title>
<style>
 body{{max-width:960px;margin:0 auto;padding:32px 20px;background:#0d1117;color:#e6edf3;
      font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;line-height:1.7}}
 h1{{font-size:1.5em;border-bottom:1px solid #30363d;padding-bottom:12px}}
 h2{{font-size:1.2em;margin-top:2em;color:#58a6ff}}
 li{{margin:.3em 0}}
 .tr{{font-family:ui-monospace,monospace;font-size:.82em;padding:2px 0;color:#8b949e;
     white-space:pre-wrap;word-break:break-all}}
 blockquote{{border-left:3px solid {badge};margin:1em 0;padding:.4em 1em;background:#161b22}}
 .score{{display:inline-block;background:{badge};color:#fff;border-radius:8px;padding:2px 10px}}
 .disclaimer{{color:#f08824;font-size:.9em}}
</style></head><body>
<div class="disclaimer">🤖 AI 生成 · 份额≠国家队持仓 · 不构成投资建议</div>
<div>综合活跃度: <span class="score">{score}/10</span>
 {'✅ agent 已复核' if reviewed else '⚠️ 未经 agent 复核'}</div>
{chr(10).join(body_lines)}
</body></html>"""
    return html


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--index", default="hs300")
    p.add_argument("--signals", default=None, help="signals JSON 路径")
    p.add_argument("--agent", default=None, help="agent_analysis JSON 路径")
    p.add_argument("--html", action="store_true", help="同时输出自包含 HTML")
    p.add_argument("--out", default="reports", help="输出目录")
    args = p.parse_args()

    signals = find_signals(args.index, args.signals)
    if not signals:
        raise SystemExit(f"找不到 signals JSON —— 先跑 compute_signals.py --index {args.index}")
    agent = find_agent(args.index, args.agent)

    md = build_md(signals, agent)
    outdir = args.out
    os.makedirs(outdir, exist_ok=True)
    date = datetime.date.today().isoformat()
    md_path = os.path.join(outdir, f"national-team-etf_{args.index}_{date}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"[ok] Markdown → {md_path}")

    if args.html:
        html = build_html(md, signals, agent)
        html_path = os.path.join(outdir, f"national-team-etf_{args.index}_{date}.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[ok] HTML     → {html_path}")

    if not (agent and agent.get("agent_reviewed")):
        print("[warn] agent_analysis.json 缺失或 agent_reviewed!=true —— 报告仅有骨架分，"
              "定性评语/评委团/Great Divide/核心结论将缺失或标红。")


if __name__ == "__main__":
    main()
