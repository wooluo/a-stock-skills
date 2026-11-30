#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wwfetch.py — 国家队ETF资金动态 · 数据采集层
数据源: https://wangwang-etf.com （汪汪队ETF观察，公开数据聚合站）
零第三方依赖，纯 Python 标准库。

作为库使用:
    from wwfetch import fetch_etf, fetch_universe, fetch_if_basis, INDEX_KEY_MAP

CLI 用法:
    python3 wwfetch.py universe                     # 49只ETF全景（含最新汇金披露）
    python3 wwfetch.py etf 510300 [--tail 30]       # 单ETF: meta+时序尾部+全部披露
    python3 wwfetch.py week hs300                   # 最近一周趋势表
    python3 wwfetch.py bundle hs300 [--tail 30]     # 组打包: 组内全部ETF+趋势+指数成交额+IF面板
    python3 wwfetch.py if [--tail 30]               # 衍生品面板: IF活跃度+基差+前20会员
    python3 wwfetch.py turnover hs300 [--tail 30]   # 指数成交额序列
    python3 wwfetch.py margin hs300 [--tail 30]     # 组口径融资余额
    python3 wwfetch.py margin-etf 510300 [--tail 30]
    python3 wwfetch.py groups                       # 分组概览

所有命令输出 JSON（stdout），并写缓存（默认 ./.cache/ww/，可用 --no-cache / --cache-dir 覆盖）。
"""

import argparse
import json
import os
import sys
import time
import urllib.request

BASE_URL = "https://wangwang-etf.com"

# display_group -> 趋势/成交额/融资数据 key（与站内 trendGroupMap 一致；无映射的组不支持趋势表）
INDEX_KEY_MAP = {
    "宽基/沪深300": "hs300",
    "宽基/上证50": "sse50",
    "宽基/上证180": "sse180",
    "宽基/中证500": "csi500",
    "宽基/中证800": "csi800",
    "宽基/中证1000": "csi1000",
    "宽基/创业板": "chinext",
    "宽基/科创50": "star50",
    "宽基/深证100": "sz100",
}

# 各类数据的缓存有效期（秒）。盘中数据建议用 --no-cache 拿最新。
DEFAULT_TTL = {
    "universe": 6 * 3600,
    "groups": 6 * 3600,
    "etf": 2 * 3600,
    "week": 2 * 3600,
    "turnover": 2 * 3600,
    "margin": 2 * 3600,
    "margin_etf": 2 * 3600,
    "if": 2 * 3600,
    "if_basis": 2 * 3600,
    "if_members": 2 * 3600,
}


def cache_dir(override: str | None = None) -> str:
    d = override or os.environ.get("WW_CACHE_DIR") or os.path.join(os.getcwd(), ".cache", "ww")
    os.makedirs(d, exist_ok=True)
    return d


def _http_get_json(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": "wwfetch/1.0 (skill script)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch(path: str, kind: str, use_cache: bool = True, cache_dir_override: str | None = None,
          ttl: int | None = None):
    """按站点相对路径取 JSON。kind 决定缓存文件名与 TTL。"""
    cdir = cache_dir(cache_dir_override)
    safe = path.replace("/", "_").replace(":", "_")
    if safe.endswith(".json"):
        safe = safe[:-5]  # 避免出现 xxx.json.json
    cpath = os.path.join(cdir, f"{safe}.json")
    ttl = ttl if ttl is not None else DEFAULT_TTL.get(kind, 3600)
    if use_cache and os.path.exists(cpath) and (time.time() - os.path.getmtime(cpath)) < ttl:
        with open(cpath, encoding="utf-8") as f:
            return json.load(f)
    data = _http_get_json(f"{BASE_URL}/{path}")
    tmp = cpath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, cpath)
    return data


# ---------------- 各接口封装 ----------------

def fetch_universe(**kw):
    """49只ETF全景: code/name/exchange/display_group/manager/最新披露比例与金额/排名。"""
    return fetch("data/universe.json", "universe", **kw)


def fetch_groups(**kw):
    """按指数分组的ETF清单（与 universe 同构，多一层 group）。"""
    return fetch("data/groups.json", "groups", **kw)


def fetch_etf(code: str, **kw):
    """
    单ETF完整载荷:
      meta: 最新前复权价/成交额/份额等快照
      series: 日频 [{date, etf_qfq_close, etf_qfq_turnover_est_yi, qfq_total_units_yi,
                     qfq_delta_units_yi, benchmark_close}]
      disclosures: 定期报告披露 [{report_date, combined_ratio_pct, combined_value_yi,
                                  total_shares_yi_qfq}]  —— 汇金+证金合并口径
    """
    code = str(code).zfill(6)
    return fetch(f"data/etfs/{code}.json", "etf", **kw)


def fetch_recent_week(index_key: str, **kw):
    """某指数ETF组合最近一周趋势表（含价格/成交额/净申赎各项历史分位）。"""
    return fetch(f"data/trends/{index_key}_recent_week.json", "week", **kw)


def fetch_index_turnover(index_key: str, **kw):
    """指数点位+成交额日序列。"""
    return fetch(f"data/index-turnover/{index_key}.json", "turnover", **kw)


def fetch_margin_index(index_key: str, **kw):
    """组口径（指数成分ETF合计）融资余额与融资净买入序列。"""
    return fetch(f"data/margin/{index_key}.json", "margin", **kw)


def fetch_margin_etf(code: str, **kw):
    """单ETF融资余额序列。"""
    code = str(code).zfill(6)
    return fetch(f"data/margin/etfs/{code}.json", "margin_etf", **kw)


def fetch_if_activity(**kw):
    """IF股指期货全合约合计: 成交额/成交量/持仓量 日序列（中金所口径）。"""
    return fetch("data/futures/hs300-if.json", "if", **kw)


def fetch_if_basis(**kw):
    """IF近月基差: 基差率 + 同DTE历史分位（8年同剩余天数样本）。"""
    return fetch("data/futures/hs300-if-basis.json", "if_basis", **kw)


def fetch_if_members(**kw):
    """IF前20会员多空持仓（中金所每日排名披露，多空两榜口径，非全市场持仓）。"""
    return fetch("data/futures/hs300-if-member-positions.json", "if_members", **kw)


# ---------------- 组合命令 ----------------

def bundle(index_key: str, tail: int = 30, use_cache: bool = True, cache_dir_override=None):
    """
    一条命令取齐某指数组的全部分析原料（compute_signals.py 内部也走这里）:
      universe行、组内各ETF(series尾部+disclosures全量)、最近一周趋势表、
      指数成交额尾部、组口径融资尾部、IF衍生品面板（hs300专属数据，其他组置null）。
    """
    universe = fetch_universe(use_cache=use_cache, cache_dir_override=cache_dir_override)
    members = [e for e in universe if INDEX_KEY_MAP.get(e.get("display_group")) == index_key]
    if not members:
        raise SystemExit(f"未知 index_key: {index_key}，可选: {sorted(set(INDEX_KEY_MAP.values()))}")

    out = {
        "meta": {"index_key": index_key, "generated_at": _now(), "source": BASE_URL,
                 "etf_count": len(members), "tail": tail},
        "etfs": [],
        "recent_week": fetch_recent_week(index_key, use_cache=use_cache, cache_dir_override=cache_dir_override),
        "index_turnover_tail": _tail_rows(
            fetch_index_turnover(index_key, use_cache=use_cache, cache_dir_override=cache_dir_override).get("rows", []),
            tail),
        "margin_index_tail": _tail_rows(
            fetch_margin_index(index_key, use_cache=use_cache, cache_dir_override=cache_dir_override).get("rows", []),
            tail),
        "if_panel": _if_panel(tail, use_cache, cache_dir_override) if index_key == "hs300" else None,
        "methodology_notes": {
            "share_is_not_position": "ETF份额≠国家队持仓，仅为代理指标；汇金/证金只在定期报告披露",
            "disclosure_lag": "披露数据滞后约一个季度",
            "basis_percentile": "基差分位为同剩余天数(DTE)8年历史样本口径",
        },
    }
    for m in members:
        payload = fetch_etf(m["code"], use_cache=use_cache, cache_dir_override=cache_dir_override)
        out["etfs"].append({
            "meta": payload.get("meta", {}),
            "disclosures": payload.get("disclosures", []),
            "series_tail": _tail_rows(payload.get("series", []), tail),
        })
    return out


def _if_panel(tail: int, use_cache: bool, cdir):
    act = fetch_if_activity(use_cache=use_cache, cache_dir_override=cdir)
    basis = fetch_if_basis(use_cache=use_cache, cache_dir_override=cdir)
    members = fetch_if_members(use_cache=use_cache, cache_dir_override=cdir)
    return {
        "activity_tail": _tail_rows(act.get("series", []), tail),
        "basis_tail": _tail_rows(basis.get("series", []), tail),
        "members_tail": _tail_rows(members.get("series", []) if isinstance(members.get("series"), list) else [], tail),
    }


def _tail_rows(rows, n):
    rows = rows or []
    return rows[-n:] if n and n > 0 else rows


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime())


# ---------------- CLI ----------------

def _emit(obj, limit_rows=40):
    """输出前裁剪超长列表，控制 token 体积。"""
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    print(text)


def main():
    p = argparse.ArgumentParser(description="wangwang-etf.com 数据采集")
    p.add_argument("cmd", choices=[
        "universe", "groups", "etf", "week", "turnover", "margin", "margin-etf",
        "if", "if-activity", "if-basis", "if-members", "bundle", "keys"])
    p.add_argument("arg", nargs="?", help="ETF代码 或 indexKey")
    p.add_argument("--tail", type=int, default=30, help="序列保留最后N行（0=全量）")
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--cache-dir", default=None)
    args = p.parse_args()
    uc = not args.no_cache

    if args.cmd == "keys":
        print(json.dumps(INDEX_KEY_MAP, ensure_ascii=False, indent=2)); return

    if args.cmd == "universe":
        _emit(fetch_universe(use_cache=uc, cache_dir_override=args.cache_dir)); return
    if args.cmd == "groups":
        _emit(fetch_groups(use_cache=uc, cache_dir_override=args.cache_dir)); return
    if args.cmd == "etf":
        if not args.arg: raise SystemExit("用法: etf <代码>")
        d = fetch_etf(args.arg, use_cache=uc, cache_dir_override=args.cache_dir)
        d["series"] = _tail_rows(d.get("series"), args.tail)
        _emit(d); return
    if args.cmd == "week":
        if not args.arg: raise SystemExit("用法: week <indexKey>")
        _emit(fetch_recent_week(args.arg, use_cache=uc, cache_dir_override=args.cache_dir)); return
    if args.cmd == "turnover":
        if not args.arg: raise SystemExit("用法: turnover <indexKey>")
        d = fetch_index_turnover(args.arg, use_cache=uc, cache_dir_override=args.cache_dir)
        d["rows"] = _tail_rows(d.get("rows"), args.tail); _emit(d); return
    if args.cmd == "margin":
        if not args.arg: raise SystemExit("用法: margin <indexKey>")
        d = fetch_margin_index(args.arg, use_cache=uc, cache_dir_override=args.cache_dir)
        d["rows"] = _tail_rows(d.get("rows"), args.tail); _emit(d); return
    if args.cmd == "margin-etf":
        if not args.arg: raise SystemExit("用法: margin-etf <代码>")
        d = fetch_margin_etf(args.arg, use_cache=uc, cache_dir_override=args.cache_dir)
        d["rows"] = _tail_rows(d.get("rows"), args.tail); _emit(d); return
    if args.cmd in ("if", "if-activity", "if-basis", "if-members"):
        key = {"if": None, "if-activity": "if", "if-basis": "if_basis", "if-members": "if_members"}[args.cmd]
        if args.cmd == "if":
            _emit(_if_panel(args.tail, uc, args.cache_dir)); return
        fn = {"if": fetch_if_activity, "if_basis": fetch_if_basis, "if_members": fetch_if_members}[key]
        d = fn(use_cache=uc, cache_dir_override=args.cache_dir)
        if isinstance(d.get("series"), list):
            d["series"] = _tail_rows(d["series"], args.tail)
        _emit(d); return
    if args.cmd == "bundle":
        if not args.arg: raise SystemExit("用法: bundle <indexKey>")
        _emit(bundle(args.arg, tail=args.tail, use_cache=uc, cache_dir_override=args.cache_dir)); return


if __name__ == "__main__":
    main()
