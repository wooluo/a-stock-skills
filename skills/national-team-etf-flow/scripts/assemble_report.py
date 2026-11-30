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


# ---------------- UZI 式自包含 HTML 仪表盘 ----------------

import charts as ch
from html import escape as _esc


def _num(v, suffix=""):
    if v is None:
        return "—"
    return f"{v:+,.1f}{suffix}" if isinstance(v, (int, float)) and v < 0 else f"{v:,.1f}{suffix}" if isinstance(v, float) else f"{v}{suffix}"


def _sign_color(v):
    if v is None:
        return "var(--text-mid)"
    return "var(--bull)" if v > 0 else "var(--bear)" if v < 0 else "var(--text-mid)"


_CSS = """
:root{--bg:#0f141b;--card:#161b22;--elevated:#1c2128;--border:#30363d;--border-hot:#484f58;
--cyan:#22d3ee;--gold:#facc15;--pink:#f472b6;--bull:#34d399;--bear:#f87171;--indigo:#818cf8;
--t-bright:#f0f6fc;--t-main:#c9d1d9;--t-mid:#8b949e;--t-dim:#6e7681;
--bull-tint:rgba(52,211,153,.14);--bear-tint:rgba(248,113,113,.14);--gold-tint:rgba(250,204,21,.12);--cyan-tint:rgba(34,211,238,.12)}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--t-main);font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;
line-height:1.65;padding:0 0 80px}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
a{color:var(--cyan)}
/* hero */
.hero{background:linear-gradient(180deg,#131a24 0%,var(--bg) 100%);border-bottom:1px solid var(--border);padding:36px 0 26px}
.hero h1{font-size:26px;color:var(--t-bright);letter-spacing:.5px}
.hero h1 .accent{color:var(--cyan)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}
.chip{font-size:12px;padding:3px 10px;border:1px solid var(--border);border-radius:99px;color:var(--t-mid);background:var(--card)}
.chip.ok{color:var(--bull);border-color:rgba(52,211,153,.4)}
.chip.warn{color:var(--gold);border-color:rgba(250,204,21,.4)}
.hero-flex{display:flex;gap:28px;align-items:center;flex-wrap:wrap;margin-top:10px}
.ring-box{flex:0 0 auto}
.hero-side{flex:1;min-width:280px}
.tagline{color:var(--t-mid);font-size:13px;margin-top:4px}
.hot{margin-top:12px;display:flex;flex-direction:column;gap:5px}
.hot .h{font-size:12.5px;color:var(--t-main);background:var(--card);border:1px solid var(--border);
border-left:3px solid var(--gold);padding:5px 10px;border-radius:6px}
.disclaimer{font-size:12px;color:var(--gold);background:var(--gold-tint);border:1px solid rgba(250,204,21,.25);
padding:8px 14px;border-radius:8px;margin-top:18px}
/* sections */
section{margin-top:34px}
.sec-title{font-size:17px;color:var(--t-bright);margin-bottom:14px;display:flex;align-items:center;gap:8px}
.sec-title .idx{font:600 11px ui-monospace,monospace;color:var(--cyan);border:1px solid var(--border);
padding:2px 7px;border-radius:5px;background:var(--card)}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(auto-fit,minmax(430px,1fr))}
.g3{grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}
.card{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px 18px}
.card-title{font-size:14px;font-weight:600;color:var(--t-bright);margin-bottom:2px}
.card-sub{font-size:12px;color:var(--t-dim);margin-bottom:8px}
.chart{width:100%;height:auto;display:block}
.empty{color:var(--t-dim);padding:26px;text-align:center;font-size:13px}
/* dim cards */
.dim{display:flex;flex-direction:column;gap:6px}
.dim-head{display:flex;justify-content:space-between;align-items:baseline}
.dim-name{font:600 12px ui-monospace,monospace;color:var(--cyan)}
.dim-score{font:700 20px ui-monospace,monospace;color:var(--t-bright)}
.dim-desc{font-size:11.5px;color:var(--t-dim)}
.bar{height:6px;border-radius:3px;background:var(--elevated);overflow:hidden}
.bar i{display:block;height:100%;border-radius:3px}
.dim-note{font-size:12px;color:var(--t-main);background:var(--elevated);border-radius:6px;padding:6px 9px}
.dim-note.na{color:var(--bear);font-size:11.5px}
.w{font-size:10.5px;color:var(--t-dim)}
/* stats row */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.stat{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px 14px}
.stat .k{font-size:11px;color:var(--t-dim)}
.stat .v{font:700 19px ui-monospace,monospace;margin-top:2px}
.stat .s{font-size:11px;color:var(--t-dim);margin-top:2px}
/* tables */
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{color:var(--t-dim);font-weight:500;text-align:left;padding:7px 8px;border-bottom:1px solid var(--border-hot);white-space:nowrap}
td{padding:7px 8px;border-bottom:1px solid var(--border);white-space:nowrap}
td.mono{font-family:ui-monospace,monospace}
tr:last-child td{border-bottom:none}
/* chat / panel */
.chat{display:flex;flex-direction:column;gap:12px}
.msg{display:flex;gap:12px}
.avatar{flex:0 0 40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center;
font-size:19px;background:var(--elevated);border:1px solid var(--border)}
.bubble{flex:1;background:var(--card);border:1px solid var(--border);border-radius:10px;padding:10px 14px}
.bubble .who{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:4px}
.bubble .name{font-weight:600;color:var(--t-bright);font-size:13.5px}
.tag{font-size:11px;padding:1px 8px;border-radius:99px;border:1px solid}
.tag.bull{color:var(--bull);border-color:rgba(52,211,153,.45);background:var(--bull-tint)}
.tag.bear{color:var(--bear);border-color:rgba(248,113,113,.45);background:var(--bear-tint)}
.tag.mid{color:var(--gold);border-color:rgba(250,204,21,.45);background:var(--gold-tint)}
.bubble .score{font:600 11px ui-monospace,monospace;color:var(--t-mid)}
.bubble .txt{font-size:13px;color:var(--t-main)}
/* great divide */
.gd-head{display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:14px}
.gd-side{flex:1;min-width:240px;padding:10px 14px;border-radius:10px;font-size:13px;border:1px solid}
.gd-side.bull{background:var(--bull-tint);border-color:rgba(52,211,153,.4);color:var(--bull)}
.gd-side.bear{background:var(--bear-tint);border-color:rgba(248,113,113,.4);color:var(--bear)}
.punchline{margin:14px 0;padding:14px 18px;border-left:4px solid var(--gold);background:var(--gold-tint);
border-radius:8px;font-size:15.5px;font-weight:600;color:var(--t-bright)}
.round{margin:10px 0;display:flex;flex-direction:column;gap:8px}
.round .rn{font:600 11px ui-monospace,monospace;color:var(--t-dim)}
.say{max-width:86%;padding:9px 13px;border-radius:10px;font-size:13px;border:1px solid}
.say.b{align-self:flex-start;background:var(--bull-tint);border-color:rgba(52,211,153,.35)}
.say.s{align-self:flex-end;background:var(--bear-tint);border-color:rgba(248,113,113,.35)}
/* conclusions & scenarios */
.concl{counter-reset:c;list-style:none;display:flex;flex-direction:column;gap:10px}
.concl li{position:relative;padding:11px 14px 11px 46px;background:var(--card);border:1px solid var(--border);
border-radius:10px;font-size:13.5px;counter-increment:c}
.concl li::before{content:counter(c);position:absolute;left:14px;top:10px;font:700 15px ui-monospace,monospace;color:var(--cyan)}
.scen{border-top:3px solid var(--border-hot)}
.scen.bull{border-top-color:var(--bull)}
.scen.base{border-top-color:var(--gold)}
.scen.bear{border-top-color:var(--bear)}
.scen .lab{font-size:12px;font-weight:600;margin-bottom:6px}
.scen.bull .lab{color:var(--bull)}.scen.base .lab{color:var(--gold)}.scen.bear .lab{color:var(--bear)}
.scen .txt{font-size:12.8px;color:var(--t-main)}
ul.risks{list-style:none;display:flex;flex-direction:column;gap:8px}
ul.risks li{padding:9px 13px;background:var(--card);border:1px solid var(--border);border-left:3px solid var(--bear);
border-radius:8px;font-size:13px}
footer{margin-top:44px;padding-top:18px;border-top:1px solid var(--border);font-size:12px;color:var(--t-dim)}
@media(max-width:640px){.g2{grid-template-columns:1fr}.hero h1{font-size:20px}}
"""


def build_html(signals, agent):
    s = signals
    meta = s["meta"]
    reviewed = bool(agent and agent.get("agent_reviewed"))
    score = s.get("overall_score")
    charts = s.get("charts") or {}
    commentary = (agent or {}).get("dim_commentary", {})
    nov = ((agent or {}).get("narrative_override") or {})
    P = []

    # ---- hero ----
    P.append(f"""<div class="hero"><div class="wrap">
<h1>国家队ETF资金动态 · <span class="accent">{_esc(meta['index_key'])}</span> 深度报告</h1>
<div class="chips">
<span class="chip">生成 {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}</span>
<span class="chip">数据源 wangwang-etf.com</span>
<span class="chip">最新数据日 {max((e.get('latest_date') or '') for e in s['etfs']) if s['etfs'] else '—'}</span>
<span class="chip {'ok' if reviewed else 'warn'}">{'✅ agent 已复核' if reviewed else '⚠️ 仅有骨架分'}</span>
</div>
<div class="hero-flex">
<div class="ring-box">{ch.score_ring(score)}</div>
<div class="hero-side">
<div class="tagline">8 维加权「国家队资金活跃度/异常度」——分高=异常活跃，方向由评委团与多空分歧解读</div>
<div class="hot">{''.join(f'<div class="h">🚨 {_esc(h)}</div>' for h in s.get('signals_hot', [])[:6]) or '<div class="h">（无异动）</div>'}</div>
</div></div>
<div class="disclaimer">⚠️ ETF份额≠国家队持仓，仅为代理指标；披露数据滞后约一季度；AI生成，仅供研究参考，不构成投资建议。</div>
</div></div><div class="wrap">""")

    # ---- 1. 仪表盘 ----
    dims = s["dimensions"]
    radar = ch.radar_chart([d["dim"].split("_", 1)[1][:7] for d in dims],
                           [d.get("score") for d in dims])
    dim_cards = []
    for d in dims:
        sc = d.get("score")
        pct = (sc or 0) * 10
        color = "var(--bull)" if (sc or 0) >= 7 else "var(--gold)" if (sc or 0) >= 5 else "var(--border-hot)"
        cm = commentary.get(d["dim"])
        note = (f'<div class="dim-note">{_esc(cm)}</div>' if cm
                else '<div class="dim-note na">⚠️ 未分析（agent 评语缺失）</div>')
        dim_cards.append(f"""<div class="card dim">
<div class="dim-head"><span class="dim-name">{_esc(d['dim'])}</span>
<span class="dim-score">{sc if sc is not None else '—'}</span></div>
<div class="dim-desc">{_esc(d['dimension'])} · <span class="w">权重{int(d['weight']*100)}%</span></div>
<div class="bar"><i style="width:{pct}%;background:{color}"></i></div>
<div class="dim-note" style="margin-top:2px;color:var(--t-dim);font-size:11.5px">🤖 {_esc(d['script_note'])}</div>
{note}</div>""")
    P.append(f"""<section>
<div class="sec-title"><span class="idx">01</span>📊 信号仪表盘 · 8 维骨架分 × agent 定性</div>
<div class="grid g2" style="grid-template-columns:minmax(0,1fr) 420px">
<div><div class="grid" style="gap:10px">{''.join(dim_cards)}</div></div>
<div class="card"><div class="card-title">维度雷达</div>
<div class="card-sub">骨架分 1-10（— = 无数据，权重已重分配）</div>{radar}</div>
</div></section>""")

    # ---- 2. 组级汇总 + 趋势图 ----
    g = s.get("group", {})
    P.append(f"""<section>
<div class="sec-title"><span class="idx">02</span>📈 组级资金汇总与趋势</div>
<div class="stats">
<div class="stat"><div class="k">组内合计份额</div><div class="v">{_num(g.get('units_total_yi'))} <span style="font-size:11px;color:var(--t-dim)">亿份</span></div></div>
<div class="stat"><div class="k">5日净申赎额</div><div class="v" style="color:{_sign_color(g.get('flow_amount_5d_yi'))}">{_num(g.get('flow_amount_5d_yi'))} <span style="font-size:11px">亿</span></div></div>
<div class="stat"><div class="k">20日净申赎额</div><div class="v" style="color:{_sign_color(g.get('flow_amount_20d_yi'))}">{_num(g.get('flow_amount_20d_yi'))} <span style="font-size:11px">亿</span></div></div>
<div class="stat"><div class="k">ETF数量</div><div class="v">{len(s['etfs'])}</div><div class="s">多管理人同步观察</div></div>
</div></section>""")

    fus = charts.get("fusion") or []
    P.append(f"""<section>
<div class="grid g2">
<div class="card"><div class="card-title">指数 × 组内合计份额 · 融合图</div>
<div class="card-sub">份额为全组前复权合计（亿份）——份额陡升段即疑似大资金申购窗口</div>
{ch.dual_line_chart([r['date'] for r in fus], [r.get('index_close') for r in fus],
                   [r.get('units_yi') for r in fus], '指数点位', '合计份额(亿份)')}</div>
<div class="card"><div class="card-title">日度净申赎金额 · 近90日</div>
<div class="card-sub">= Σ(份额变动×当日均价)，绿=净申购 / 红=净赎回（悬停看数值）</div>
{ch.flow_bar_chart([r['date'] for r in (charts.get('flow_daily') or [])],
                   [r.get('flow_yi') for r in (charts.get('flow_daily') or [])])}</div>
</div></section>""")

    # ---- 3. 衍生品与杠杆 ----
    basis = charts.get("basis") or []
    margin = charts.get("margin") or []
    ifp = (s.get("raw_extras") or {}).get("if_panel") or {}
    stats_html = ""
    if ifp:
        b_last = (ifp.get("basis_tail") or [])[-1] if ifp.get("basis_tail") else {}
        a_last = (ifp.get("activity_tail") or [])[-1] if ifp.get("activity_tail") else {}
        m_last = (ifp.get("members_tail") or [])[-1] if ifp.get("members_tail") else {}
        lw, sw = m_last.get("top20_long_wan"), m_last.get("top20_short_wan")
        stats_html = f"""<div class="stats" style="margin-top:12px">
<div class="stat"><div class="k">IF基差率</div><div class="v" style="color:{'var(--bull)' if (b_last.get('basis_rate_pct') or 0) > 0 else 'var(--bear)'}">{b_last.get('basis_rate_pct', 0):+.2f}%</div><div class="s">同DTE分位 {b_last.get('same_dte_percentile', '—')}</div></div>
<div class="stat"><div class="k">IF持仓量</div><div class="v">{a_last.get('open_interest_wan', 0):.1f}<span style="font-size:11px">万手</span></div><div class="s">成交额 {a_last.get('turnover_yi', 0):.0f}亿</div></div>
<div class="stat"><div class="k">前20会员多空比</div><div class="v">{(lw/sw) if lw and sw else '—'}</div><div class="s">多{lw or '—'} / 空{sw or '—'} 万手</div></div>
</div>"""
    deriv_cards = []
    if basis:
        deriv_cards.append(f"""<div class="card"><div class="card-title">IF近月基差率走势</div>
<div class="card-sub">同剩余天数(DTE)8年历史分位对照（悬停看日期）——升水极值=多头拥挤或缺套保</div>
{ch.line_chart([r['date'] for r in basis], [r.get('basis_rate_pct') for r in basis], color="#facc15", unit="%")}</div>""")
    if margin:
        deriv_cards.append(f"""<div class="card"><div class="card-title">指数成分股融资余额</div>
<div class="card-sub">大盘杠杆资金情绪参照——与ETF申赎背离=机构接力指纹</div>
{ch.line_chart([r['date'] for r in margin], [r.get('index_financing_balance_yi') for r in margin], color="#818cf8")}</div>""")
    if deriv_cards or stats_html:
        P.append(f"""<section>
<div class="sec-title"><span class="idx">03</span>🎛 衍生品与杠杆面板{'' if ifp else '（IF面板仅沪深300组）'}</div>
{stats_html}
<div class="grid g2" style="margin-top:14px">{''.join(deriv_cards)}</div></section>""")

    # ---- 4. 汇金披露表 ----
    disc_rows = []
    for e in s["etfs"]:
        for d in e.get("disclosures", []):
            vd = d.get("value_delta_yi")
            disc_rows.append(
                f"<tr><td>{_esc(e['name'])}</td><td class='mono'>{d.get('report_date')}</td>"
                f"<td class='mono'>{d.get('combined_ratio_pct')}</td>"
                f"<td class='mono'>{d.get('combined_value_yi')}</td>"
                f"<td class='mono' style='color:{_sign_color(vd)}'>{f'{vd:+.1f}' if vd is not None else '—'}</td></tr>")
    P.append(f"""<section>
<div class="sec-title"><span class="idx">04</span>🏛 汇金+证金披露持仓追踪（季度 · 滞后约一季度）</div>
<div class="card" style="overflow-x:auto"><table>
<tr><th>ETF</th><th>报告期</th><th>合计占比%</th><th>持有市值(亿)</th><th>市值变动(亿)</th></tr>
{''.join(disc_rows)}</table></div></section>""")

    # ---- 5. 逐ETF表 ----
    etf_rows = []
    for e in s["etfs"]:
        streak = ""
        if e.get("flow_streak_days"):
            arrow = "申" if e.get("flow_streak_sign", 0) > 0 else "赎"
            streak = f"连{e['flow_streak_days']}日净{arrow}"
        f5 = e.get("flow_amount_5d_yi")
        etf_rows.append(
            f"<tr><td>{_esc(e['name'])}</td><td>{_esc(e.get('manager') or '')}</td>"
            f"<td class='mono'>{e.get('units_latest_yi')}</td>"
            f"<td class='mono' style='color:{_sign_color(f5)}'>{f'{f5:+.1f}' if f5 is not None else '—'}</td>"
            f"<td class='mono'>{e.get('max_single_day_flow_pct') or '—'}</td>"
            f"<td class='mono'>{e.get('turnover_pct_5d_avg') or '—'}</td>"
            f"<td>{streak or '—'}</td></tr>")
    P.append(f"""<section>
<div class="sec-title"><span class="idx">05</span>📋 逐ETF信号明细</div>
<div class="card" style="overflow-x:auto"><table>
<tr><th>ETF</th><th>管理人</th><th>份额(亿)</th><th>5日净申赎(亿)</th><th>单日异动分位</th><th>5日成交分位</th><th>连续方向</th></tr>
{''.join(etf_rows)}</table></div></section>""")

    # ---- 6. 评委团 ----
    panel = (agent or {}).get("panel") or []
    avatars = ["🎯", "📐", "🎛", "🧠", "🛡"]
    msgs = []
    for i, pm in enumerate(panel):
        v = str(pm.get("verdict", ""))
        cls = "bull" if any(k in v for k in ("护盘", "加码", "确认", "买入")) else \
              "bear" if any(k in v for k in ("拥挤", "减", "反向", "风险", "怀疑")) else "mid"
        msgs.append(f"""<div class="msg"><div class="avatar">{avatars[i % len(avatars)]}</div>
<div class="bubble"><div class="who"><span class="name">{_esc(pm.get('persona'))}</span>
<span class="tag {cls}">{_esc(v)}</span><span class="score">信心 {pm.get('score')}/10</span></div>
<div class="txt">{_esc(pm.get('comment'))}</div></div></div>""")
    if msgs:
        consensus = (agent or {}).get("panel_consensus")
        P.append(f"""<section>
<div class="sec-title"><span class="idx">06</span>🎭 评委团审判席</div>
<div class="card"><div class="chat">{''.join(msgs)}</div>
{f'<div class="punchline" style="border-left-color:var(--cyan);background:var(--cyan-tint)">🤝 评委团共识：{_esc(consensus)}</div>' if consensus else ''}</div></section>""")

    # ---- 7. Great Divide ----
    gd = (agent or {}).get("great_divide") or {}
    if gd:
        rounds = []
        for i, r in enumerate(gd.get("rounds", []), 1):
            rounds.append(f"""<div class="round"><div class="rn">ROUND {i}</div>
<div class="say b">🐂 {_esc(r.get('bull_say'))}</div>
<div class="say s">🐻 {_esc(r.get('bear_say'))}</div></div>""")
        P.append(f"""<section>
<div class="sec-title"><span class="idx">07</span>⚔️ 多空大分歧 · Great Divide</div>
<div class="card">
<div class="gd-head">
<div class="gd-side bull">🐂 多方 · {_esc(gd.get('bull_label') or '')}</div>
<div class="gd-side bear">🐻 空方 · {_esc(gd.get('bear_label') or '')}</div>
</div>
{f'<div class="punchline">💥 {_esc(gd["punchline"])}</div>' if gd.get('punchline') else ''}
{''.join(rounds)}</div></section>""")

    # ---- 8. 核心结论 ----
    core = nov.get("core_conclusion")
    core_html = ""
    if isinstance(core, list) and core:
        core_html = f"<ol class='concl'>{''.join(f'<li>{_esc(c)}</li>' for c in core)}</ol>"
    elif core:
        core_html = f"<ol class='concl'><li>{_esc(core)}</li></ol>"
    else:
        core_html = '<div class="card"><div class="empty">⚠️ 未经 agent 叙事合成——请先完成分析环节再出正式报告</div></div>'
    P.append(f"""<section>
<div class="sec-title"><span class="idx">08</span>🎯 核心结论</div>{core_html}</section>""")

    # ---- 9. 情景推演 ----
    scen = nov.get("scenarios") or {}
    if scen:
        scen_labels = {"bull": "🐂 乐观情景", "base": "⚖️ 基准情景", "bear": "🐻 谨慎情景"}
        sc_cards = "".join(
            f'<div class="card scen {k}"><div class="lab">{scen_labels.get(k, k)}</div>'
            f'<div class="txt">{_esc(v)}</div></div>'
            for k, v in scen.items())
        P.append(f"""<section>
<div class="sec-title"><span class="idx">09</span>🌤 情景推演</div>
<div class="grid g3">{sc_cards}</div></section>""")

    # ---- 10. 风险 ----
    risks = nov.get("risks") or []
    if risks:
        P.append(f"""<section>
<div class="sec-title"><span class="idx">10</span>⚠️ 风险与方法论提示</div>
<ul class="risks">{''.join(f'<li>{_esc(r)}</li>' for r in risks)}</ul></section>""")

    # ---- footer ----
    P.append(f"""<footer>
数据源 <a href="https://wangwang-etf.com">wangwang-etf.com</a>（公开数据聚合，非官方口径）·
份额为前复权口径 · 分位基准 2024-01-01 起自身历史 · 骨架分由脚本计算，定性部分由 AI agent 生成<br>
本报告不构成投资建议 · generated by national-team-etf-flow skill (UZI-style workflow)
</footer></div></body></html>""")

    title = f"国家队ETF资金动态 · {meta['index_key']}"
    return ("<!DOCTYPE html>\n<html lang=\"zh\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            f"<title>{_esc(title)}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
            + "".join(P))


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
        html = build_html(signals, agent)
        html_path = os.path.join(outdir, f"national-team-etf_{args.index}_{date}.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[ok] HTML     → {html_path}")

    if not (agent and agent.get("agent_reviewed")):
        print("[warn] agent_analysis.json 缺失或 agent_reviewed!=true —— 报告仅有骨架分，"
              "定性评语/评委团/Great Divide/核心结论将缺失或标红。")


if __name__ == "__main__":
    main()
