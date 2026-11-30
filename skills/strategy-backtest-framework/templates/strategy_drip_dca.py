"""
红利再投资(DRIP)定投回测模板
初始投入 + 月定投 + 分红自动再买入 → 与红利取现/纯持有对比

用法:
  1. 修改 ALL_DIVIDENDS 分红数据（从问财获取，见 references/dividend-data-retrieval.md）
  2. 修改代码/名称/回测周期
  3. env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY python3 strategy_drip_dca.py
"""
import json, os, math
from datetime import datetime

CACHE_DIR = os.path.expanduser("~/oddindicators/data/klines_cache")

# ============================================================
# 配置区
# ============================================================
CODE = "600036"           # 股票代码
NAME = "招商银行"
INITIAL = 500000          # 初始投入
MONTHLY_ADD = 5000        # 每月定投
TAX_RATE = 0.10           # 分红税率(持股>1年免, 1月~1年10%, <1月20%)

# 回测周期
PERIODS = [
    ("10年", "2016-08-01", "2026-07-31"),
    ("15年", "2011-08-01", "2026-07-31"),
]

# ============================================================
# 分红数据 (格式: (除权除息日, 每股派息税前/元))
# ⚠️ 关键: 除权日在次年7月(年报)或次年1月(中报)
# 必须用问财确认，不要猜测
# ============================================================
ALL_DIVIDENDS = [
    # TODO: 填入实际分红数据
    # ("2024-07-11", 1.972),  # 财年2023年报 (wencai: 除权除息日[20231231]=20240711)
    # ("2025-07-11", 2.000),  # 财年2024年报
]

def get_vol(k):
    v = k.get("volume") or k.get("vol")
    if v and float(v) > 0:
        return float(v) if k.get("volume") else float(v) * 100
    return 0

def load_klines(code):
    fp = os.path.join(CACHE_DIR, f"{code}.json")
    with open(fp) as f:
        d = json.load(f)
    return d if isinstance(d, list) else d.get("klines", [])

def drip_dca_backtest(klines, start_date, end_date, initial, monthly_add, tax_rate):
    """红利再投资定投"""
    klines = [k for k in klines if k["date"] >= start_date and k["date"] <= end_date]
    if len(klines) < 20:
        return None

    total_invest = initial
    total_shares = initial / klines[0]["open"]
    total_div_gross = 0
    total_div_tax = 0
    total_div_reinvested = 0

    peak_value = total_shares * klines[0]["close"]
    max_dd, max_dd_date = 0, start_date
    yearly_div_gross = {}
    last_month, processed = -1, set()

    for k in klines:
        date, price = k["date"], k["close"]
        month = int(date[5:7])

        # 每月定投
        if month != last_month:
            last_month = month
            total_shares += monthly_add / price
            total_invest += monthly_add

        # 分红再投资 — ⚠️ div_date >= start_date 是关键边界!
        for div_date, div_per_share in ALL_DIVIDENDS:
            if div_date not in processed and div_date >= start_date and date >= div_date and total_shares > 0:
                processed.add(div_date)
                div_gross = total_shares * div_per_share
                div_tax = div_gross * tax_rate
                div_net = div_gross - div_tax
                total_div_gross += div_gross
                total_div_tax += div_tax
                total_div_reinvested += div_net
                if price > 0:
                    total_shares += div_net / price
                year = int(date[:4])
                yearly_div_gross[year] = yearly_div_gross.get(year, 0) + div_gross

        # 最大回撤
        current_value = total_shares * price
        if current_value > peak_value:
            peak_value = current_value
        dd = (peak_value - current_value) / peak_value if peak_value > 0 else 0
        if dd > max_dd:
            max_dd, max_dd_date = dd, date

    final_price = klines[-1]["close"]
    final_value = total_shares * final_price
    pnl = final_value - total_invest
    years = len(klines) / 244
    cagr = ((final_value / total_invest) ** (1 / years) - 1) * 100 if years > 0 and final_value > 0 else 0
    recent_div = sum(a for d, a in ALL_DIVIDENDS if d >= klines[-1]["date"][:4])
    div_yield = recent_div / final_price * 100 if final_price > 0 else 0

    return {
        "years": years, "first_price": klines[0]["close"], "final_price": final_price,
        "total_invest": total_invest, "final_value": final_value, "total_shares": total_shares,
        "avg_cost": total_invest / total_shares, "pnl": pnl,
        "ret_pct": pnl / total_invest * 100, "cagr": cagr,
        "max_dd": max_dd * 100, "max_dd_date": max_dd_date,
        "total_div_gross": total_div_gross, "total_div_tax": total_div_tax,
        "total_div_reinvested": total_div_reinvested, "yearly_div_gross": yearly_div_gross,
        "div_yield": div_yield,
    }

def drip_cash_backtest(klines, start_date, end_date, initial, monthly_add, tax_rate):
    """定投+红利取现(不 reinvest)"""
    klines = [k for k in klines if k["date"] >= start_date and k["date"] <= end_date]
    if len(klines) < 20:
        return None

    total_invest = initial
    total_shares = initial / klines[0]["open"]
    total_div_cash = 0
    last_month, processed = -1, set()

    for k in klines:
        date, price = k["date"], k["close"]
        month = int(date[5:7])
        if month != last_month:
            last_month = month
            total_shares += monthly_add / price
            total_invest += monthly_add
        for div_date, div_per_share in ALL_DIVIDENDS:
            if div_date not in processed and div_date >= start_date and date >= div_date and total_shares > 0:
                processed.add(div_date)
                total_div_cash += total_shares * div_per_share * (1 - tax_rate)

    share_value = total_shares * klines[-1]["close"]
    final_value = share_value + total_div_cash
    total_return = final_value - total_invest
    years = len(klines) / 244
    cagr = ((final_value / total_invest) ** (1/years) - 1) * 100 if years > 0 and final_value > 0 else 0
    return {"total_invest": total_invest, "final_value": final_value, "share_value": share_value,
            "total_div_cash": total_div_cash, "pnl": total_return, "ret_pct": total_return/total_invest*100, "cagr": cagr}

# ============================================================
# 运行
# ============================================================
if __name__ == "__main__":
    klines = load_klines(CODE)
    if not klines:
        print(f"ERROR: 无K线数据 {CODE}")
        exit(1)

    print(f"K线: {len(klines)}条 {klines[0]['date']} ~ {klines[-1]['date']}")
    print(f"分红记录: {len(ALL_DIVIDENDS)}条")

    for label, start, end in PERIODS:
        r_drip = drip_dca_backtest(klines, start, end, INITIAL, MONTHLY_ADD, TAX_RATE)
        r_cash = drip_cash_backtest(klines, start, end, INITIAL, MONTHLY_ADD, TAX_RATE)
        if not r_drip or not r_cash:
            print(f"\n{label}: 数据不足"); continue

        first_p, last_p = r_drip["first_price"], r_drip["final_price"]
        bh_pct = (last_p - first_p) / first_p * 100
        bh_final = INITIAL * (1 + bh_pct / 100)

        print(f"\n{'='*70}")
        print(f"  【{NAME} {label}DRIP定投: {start} ~ {end}】")
        print(f"{'='*70}")
        print(f"  起始价: {first_p:.2f} → 最新: {last_p:.2f} (股价{bh_pct:+.1f}%)")
        print(f"  总投入: {r_drip['total_invest']/10000:.1f}万 | 持有{r_drip['total_shares']:,.0f}股 | 均价{r_drip['avg_cost']:.2f}")
        print(f"  分红再投: {r_drip['total_div_gross']/10000:.1f}万(税前) → {r_drip['total_div_reinvested']/10000:.1f}万(税后)")
        print(f"  终值: {r_drip['final_value']/10000:.1f}万 | 盈亏{r_drip['pnl']/10000:+.1f}万 ({r_drip['ret_pct']:+.1f}%)")
        print(f"  年化: {r_drip['cagr']:+.2f}% | 最大回撤: {r_drip['max_dd']:.1f}% ({r_drip['max_dd_date']}) | 股息率: {r_drip['div_yield']:.2f}%")
        print(f"\n  {'策略':<20} {'投入':>8} {'终值':>8} {'盈亏':>8} {'收益率':>7} {'年化':>6}")
        print(f"  {'─'*60}")
        print(f"  {'A:定投+红利再投':<20} {r_drip['total_invest']/10000:.0f}万 {r_drip['final_value']/10000:.0f}万 {r_drip['pnl']/10000:+.0f}万 {r_drip['ret_pct']:+.1f}% {r_drip['cagr']:+.1f}%")
        print(f"  {'B:定投+红利取现':<20} {r_cash['total_invest']/10000:.0f}万 {r_cash['final_value']/10000:.0f}万 {r_cash['pnl']/10000:+.0f}万 {r_cash['ret_pct']:+.1f}% {r_cash['cagr']:+.1f}%")
        print(f"  {'C:一次性买入持有':<20} {INITIAL/10000:.0f}万 {bh_final/10000:.0f}万 {(bh_final-INITIAL)/10000:+.0f}万 {bh_pct:+.1f}% N/A")
        print(f"\n  DRIP vs 取现: 多赚{(r_drip['final_value']-r_cash['final_value'])/10000:+.1f}万(复利)")
