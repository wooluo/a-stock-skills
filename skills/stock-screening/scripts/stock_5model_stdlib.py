#!/usr/bin/env python3
"""
个股五模型分析（纯stdlib降级版，无pandas/arch/hmmlearn依赖）

用法：
  python3 ~/.hermes/skills/dogfood/stock-screening/scripts/stock_5model_stdlib.py 002555 300277
  python3 ~/.hermes/skills/dogfood/stock-screening/scripts/stock_5model_stdlib.py 三七互娱 汽轮科技

数据源：
  - K线：腾讯前复权API（qfqday key，120日）
  - 实时行情：新浪API（GBK编码）

五模型（各20分满分）：
  1. HMM替代 → MA30×1.05/0.95趋势状态判断
  2. Kelly → 60日μ/σ² quarter-kelly + 肥尾惩罚
  3. PCA替代 → 4均线排列打分（MA5/10/20/60）
  4. GARCH替代 → 20日年化波动率分层
  5. 量价背离 → 威科夫5状态

输出：技术面指标 + 五模型评分表 + 评级 + 止损止盈建议 + Kelly仓位
"""
import json, os, math, sys, urllib.request

def fetch_klines(code):
    """腾讯日K前复权API"""
    prefix = 'sh' if code.startswith(('6','5','9')) else 'sz'
    url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix}{code},day,,,120,qfq'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    raw = data['data'][f'{prefix}{code}'].get('qfqday') or data['data'][f'{prefix}{code}'].get('day')
    klines = []
    for k in raw:
        klines.append({
            'date': k[0], 'open': float(k[1]), 'close': float(k[2]),
            'high': float(k[3]), 'low': float(k[4]),
            'vol': float(k[5]) if len(k) > 5 and k[5] and isinstance(k[5], (int, float, str)) else 0,
            'amount': float(k[6]) if len(k) > 6 and k[6] and isinstance(k[6], (int, float, str)) else 0,
        })
        if klines[-1]['amount'] == 0 and klines[-1]['vol'] > 0:
            klines[-1]['amount'] = klines[-1]['vol'] * klines[-1]['close']
    return klines

def fetch_realtime(code):
    """新浪实时行情"""
    prefix = 'sh' if code.startswith(('6','5','9')) else 'sz'
    url = f'https://hq.sinajs.cn/list={prefix}{code}'
    req = urllib.request.Request(url, headers={'Referer': 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    raw = resp.read().decode('gbk')
    fields = raw.split('"')[1].split(',')
    return {
        'name': fields[0],
        'price': float(fields[3]) if float(fields[3]) > 0 else float(fields[2]),
    }

def resolve_code(arg):
    """如果是中文名称，用新浪suggest API查代码"""
    if arg.isdigit() and len(arg) == 6:
        return arg, ''
    # 搜索
    import urllib.parse
    url = f'https://suggest3.sinajs.cn/suggest/type=&key={urllib.parse.quote(arg)}'
    req = urllib.request.Request(url, headers={'Referer': 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    raw = resp.read().decode('gbk')
    parts = raw.split('"')[1].split(';')[0].split(',')
    if len(parts) >= 4:
        code = parts[3].replace('sh', '').replace('sz', '').replace('bj', '')
        return code, parts[0]
    return arg, ''

def calc_rsi(closes, period=14):
    if len(closes) < period + 1: return 50.0
    gains = losses = 0
    for i in range(-period, 0):
        diff = closes[i] - closes[i-1]
        if diff >= 0: gains += diff
        else: losses += abs(diff)
    avg_g = gains / period
    avg_l = losses / period if losses else 1e-10
    rs = avg_g / avg_l if avg_l else 0
    return 100 - 100 / (1 + rs)

def calc_ma(closes, n):
    if len(closes) < n: return 0
    return sum(closes[-n:]) / n

def analyze(code, name_label=''):
    klines = fetch_klines(code)
    if not klines or len(klines) < 60:
        print(f"{code}: K线不足60条，跳过")
        return

    try:
        rt = fetch_realtime(code)
        rt_name = rt['name']
        display_price = rt['price']
    except:
        rt_name = name_label
        display_price = klines[-1]['close']

    last = klines[-1]
    last_date = last['date']
    price = float(last['close'])
    closes = [k['close'] for k in klines]

    # 均线
    ma5 = calc_ma(closes, 5); ma10 = calc_ma(closes, 10)
    ma20 = calc_ma(closes, 20); ma60 = calc_ma(closes, 60)
    ma30 = calc_ma(closes, 30)
    rsi = calc_rsi(closes)

    # 量比
    last_amt = last.get('amount', 0) or price * last.get('vol', 0)
    prev_amts = [k.get('amount', 0) or k['close'] * k.get('vol', 0) for k in klines[-6:-1]]
    avg_amt = sum(prev_amts) / len(prev_amts) if prev_amts else 0
    vol_ratio = (last_amt / avg_amt) if avg_amt > 0 else 0

    # 涨幅
    close_5ago = closes[-6] if len(closes) >= 6 else price
    close_10ago = closes[-11] if len(closes) >= 11 else price
    gain_5d = (price - close_5ago) / close_5ago * 100
    gain_10d = (price - close_10ago) / close_10ago * 100

    # 波动率
    returns = [(closes[i] - closes[i-1]) / closes[i-1] for i in range(-20, 0)]
    mean_r = sum(returns) / len(returns)
    var_r = sum((r - mean_r)**2 for r in returns) / len(returns)
    vol_pct = math.sqrt(var_r) * math.sqrt(252)

    # 超额峰度
    ret60 = [(closes[i] - closes[i-1]) / closes[i-1] for i in range(-min(60, len(closes)-1), 0)]
    mean60 = sum(ret60) / len(ret60)
    std60 = math.sqrt(sum((r - mean60)**2 for r in ret60) / len(ret60)) or 1e-10
    kurt = sum(((r - mean60) / std60)**4 for r in ret60) / len(ret60) - 3

    # ═══════ 五模型评分 ═══════
    # 1. HMM替代
    if price > ma30 * 1.05: hmm_state, hmm_score = '强势', 20
    elif price < ma30 * 0.95: hmm_state, hmm_score = '弱势', 3
    else: hmm_state, hmm_score = '震荡', 10

    # 2. Kelly
    mu60 = sum(ret60) / len(ret60) * 252
    sigma60 = math.sqrt(sum((r - mean60)**2 for r in ret60) / len(ret60) * 252)
    kelly_full = mu60 / (sigma60**2) if sigma60 > 0 else 0
    penalty = min(kurt / 20.0, 0.5)
    kelly_adj = kelly_full * (1 - penalty)
    kelly_q = kelly_adj / 4
    if hmm_state == '震荡': kelly_q *= 0.7
    elif hmm_state == '弱势': kelly_q *= 0.3
    if kelly_q >= 0.12: kelly_score = 20
    elif kelly_q >= 0.05: kelly_score = 12
    elif kelly_q > 0: kelly_score = 6
    else: kelly_score = 0

    # 3. PCA替代
    above_count = sum([price > ma5, price > ma10, price > ma20, price > ma60])
    ma_aligned = (ma5 > ma10 > ma20)
    if above_count >= 4 and ma_aligned: pca_state, pca_score = '强势多头', 20
    elif above_count >= 3: pca_state, pca_score = '偏多', 15
    elif above_count == 2: pca_state, pca_score = '中性', 8
    elif above_count == 1: pca_state, pca_score = '偏空', 3
    else: pca_state, pca_score = '空头', 0

    # 4. GARCH替代
    daily_vol = vol_pct / math.sqrt(252)
    sl_pct = 2.5 * daily_vol * math.sqrt(5)
    tp_pct = 3.5 * daily_vol * math.sqrt(5)
    trail_pct = 1.5 * daily_vol * math.sqrt(5)
    if 0.20 <= vol_pct <= 0.45: garch_score = 20; vol_label = '适波'
    elif vol_pct < 0.20: garch_score = 12; vol_label = '低波'
    else: garch_score = 5; vol_label = '高波'

    # 5. 量价背离
    if gain_5d > 3 and vol_ratio > 1.5: vp_state, vp_score = '放量突破', 18
    elif gain_5d > 1 and vol_ratio > 1.1: vp_state, vp_score = '量价齐升', 15
    elif abs(gain_5d) < 1 and vol_ratio < 0.8: vp_state, vp_score = '缩量蓄势', 14
    elif -5 < gain_5d < -2 and vol_ratio < 0.7: vp_state, vp_score = '缩量洗盘', 12
    elif vol_ratio > 1.3 and gain_5d < 0.5: vp_state, vp_score = '放量滞涨', 4
    elif vol_ratio > 1.2 and gain_5d < -0.5: vp_state, vp_score = '量增价滞', 3
    elif gain_5d < -1 and vol_ratio < 0.8: vp_state, vp_score = '缩量下跌', 3
    elif gain_5d < -3 and vol_ratio > 1.5: vp_state, vp_score = '放量暴跌', 2
    else: vp_state, vp_score = '正常', 10

    # 矛盾惩罚
    pen = 0
    if hmm_state == '强势' and pca_state in ('偏空', '空头'): pen = -15
    elif hmm_state == '弱势' and pca_state in ('偏多', '强势多头'): pen = -15

    total = hmm_score + kelly_score + pca_score + garch_score + vp_score + pen

    # 资金面代理
    fund_signal = ''
    if vol_ratio >= 1.8 and gain_5d <= 5:
        fund_signal = f'量价背离(强度{min(vol_ratio/3,1.0):.2f})'
    if gain_10d < -8 and price > close_5ago and vol_ratio > 1.5:
        fund_signal = f'恐慌反转(强度{min(abs(gain_10d)/15,1)*min(vol_ratio/3,1):.2f})'
    if vol_ratio < 0.8 and abs(gain_5d) < 3:
        fund_signal = '悄然吸筹(强度0.30)'

    above_ma60 = price > ma60
    ma60_pct = (price - ma60) / ma60 * 100 if ma60 else 0

    # ═══════ 输出 ═══════
    sep = '━' * 60
    print(f"\n{sep}")
    print(f"  {rt_name}({code})  现价:{display_price:.2f}  K线截止:{last_date}")
    print(f"{sep}")
    print(f"  技术面:")
    print(f"    MA5={ma5:.2f}  MA10={ma10:.2f}  MA20={ma20:.2f}  MA60={ma60:.2f}")
    print(f"    RSI={rsi:.1f}  量比={vol_ratio:.2f}  5日={gain_5d:+.1f}%  10日={gain_10d:+.1f}%")
    print(f"    年化波动={vol_pct*100:.1f}%({vol_label})  峰度={kurt:.1f}  MA60偏离={ma60_pct:+.1f}%")
    print(f"\n  五模型评分:")
    print(f"    {'模型':<12} {'状态':<12} {'得分':>4}")
    print(f"    {'─'*32}")
    print(f"    {'HMM':<12} {hmm_state:<12} {hmm_score:>4}")
    print(f"    {'Kelly':<12} {f'{kelly_q*100:.0f}%':<12} {kelly_score:>4}")
    print(f"    {'PCA':<12} {pca_state:<12} {pca_score:>4}")
    print(f"    {'GARCH':<12} {vol_label:<12} {garch_score:>4}")
    print(f"    {'量价':<12} {vp_state:<12} {vp_score:>4}")
    if pen: print(f"    {'矛盾惩罚':<12} {'HMM-PCA矛盾':<12} {pen:>4}")
    print(f"    {'─'*32}")
    print(f"    {'总分':<12} {'':<12} {total:>3}/100")

    if total >= 75: grade = '🔥 强烈关注'
    elif total >= 60: grade = '✅ 值得关注'
    elif total >= 45: grade = '⚠️ 谨慎观望'
    elif total >= 30: grade = '🔶 弱势'
    else: grade = '🔴 危险'
    print(f"\n  评级: {grade}")
    print(f"  止损:-{sl_pct*100:.1f}%  止盈:+{tp_pct*100:.1f}%  回落:{trail_pct*100:.1f}%")
    print(f"  Kelly仓位:{kelly_q*100:.1f}%  MA60:{'📈上方' if above_ma60 else '⚠️下方'}")
    if fund_signal:
        print(f"  资金面: {fund_signal}")

def main():
    args = sys.argv[1:]
    if not args:
        print("用法: python3 stock_5model_stdlib.py 002555 300277")
        print("     python3 stock_5model_stdlib.py 三七互娱 汽轮科技")
        sys.exit(1)

    print("═══ 个股五模型分析（纯stdlib版）═══\n")

    for arg in args:
        code, name = resolve_code(arg)
        try:
            analyze(code, name)
        except Exception as e:
            print(f"\n{arg}({code}) 分析失败: {e}")
            import traceback; traceback.print_exc()

if __name__ == '__main__':
    main()
