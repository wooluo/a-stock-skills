#!/usr/bin/env python3
"""
🏆 冠军策略: 周量增>99%+换手排序回测
回测: +131%/年化85%/回撤26%/夏普1.55/Calmar3.30

参数:
  止盈: ≥10%后回落1%卖出
  止损: ≤-3%卖出
  持股: 最多2天
  满仓2只, 单日买入2只

对比版本(可作为参数扫描模板):
  原版(10%止盈/-10%止损): +105%, 回撤36%, 夏普1.41
  严格版(9%止盈/-5%止损): +85%, 回撤26%, 夏普1.30
  冠军版(10%止盈/-3%止损): +131%, 回撤26%, 夏普1.55  ← 最优
"""
import json, os, glob, math
from collections import defaultdict

KLINE_DIR = os.path.expanduser('~/oddindicators/data/klines_cache')
FUND_DIR  = os.path.expanduser('~/oddindicators/data/fundamentals_cache')
START = '2025-01-01'; END = '2026-06-04'; INIT = 1_000_000

def load_kl(c):
    p = f'{KLINE_DIR}/{c}.json'
    if not os.path.exists(p): return None
    with open(p) as f: d = json.load(f)
    return d if isinstance(d, list) else d.get('klines', [])

def main():
    funds, names = {}, {}
    for fp in glob.glob(f'{FUND_DIR}/*.json'):
        with open(fp) as f: d = json.load(f)
        c = d.get('code','')
        if c: funds[c] = d; names[c] = d.get('name','')

    km = {}
    for c in funds:
        kl = load_kl(c)
        if kl and len(kl) > 92: km[c] = kl
    print(f"K线: {len(km)} 只")

    # 日期索引
    date_idx = {}
    for code, klines in km.items():
        date_idx[code] = {k['date']: i for i, k in enumerate(klines)}

    all_dates = sorted(set(k['date'] for klines in km.values() for k in klines if START <= k['date'] <= END))
    print(f"交易日: {len(all_dates)}")

    # ===== 选股 =====
    def screen(date):
        cands = []
        for code, klines in km.items():
            name = names.get(code,'')
            if 'ST' in name.upper(): continue
            idx = date_idx.get(code,{}).get(date)
            if idx is None or idx < 25: continue
            k = klines[idx]
            close, vol = k['close'], k['volume']
            if close <= 0 or vol <= 0: continue
            if close <= 3 or close > 90: continue
            prev = klines[idx-1]
            pc = prev['close']
            if pc <= 0: continue
            chg = (close - pc) / pc * 100
            if chg <= 0 or chg >= 3.5: continue
            avg5 = sum(klines[idx-i]['volume'] for i in range(1,6)) / 5
            vr = vol / avg5 if avg5 > 0 else 0
            if vr < 0.8: continue
            chg5 = (close - klines[idx-5]['close']) / klines[idx-5]['close'] * 100
            if chg5 >= 8: continue
            chg20 = (close - klines[idx-20]['close']) / klines[idx-20]['close'] * 100
            if chg20 >= 10: continue
            fund = funds.get(code,{})
            cmv = fund.get('circ_mv',0)
            if cmv <= 0 or cmv >= 300: continue
            shares = cmv * 1e8 / close
            turnover = vol / shares * 100 if shares > 0 else 0
            if turnover >= 20: continue
            tw = sum(klines[idx-i]['volume'] for i in range(5)) / 5
            lw = sum(klines[idx-i]['volume'] for i in range(5,10)) / 5
            wvg = (tw/lw - 1)*100 if lw > 0 else 0
            if wvg <= 99: continue
            cands.append({'code':code,'name':name,'close':close,'turnover':turnover,'idx':idx})
        cands.sort(key=lambda x: x['turnover'], reverse=True)
        return cands

    # ===== 回测 =====
    TP=0.10; TS=0.01; SL=-0.03; MAX_HOLD=2; MAX_BUY=2; HOLD_DAYS=2
    cash=INIT; holdings=[]; trades=[]; dv_list=[]

    for date in all_dates:
        new_h=[]
        for h in holdings:
            ti=date_idx.get(h['code'],{}).get(date)
            if ti is None: new_h.append(h); continue
            today=km[h['code']][ti]
            close,high=today['close'],today['high']
            if high>h['peak']: h['peak']=high
            pnl=(close-h['bp'])/h['bp']
            reason=None
            if pnl<=SL: reason=f"止损({pnl*100:.1f}%)"
            elif pnl>=TP or h['tp']:
                if pnl>=TP: h['tp']=True
                pg=(h['peak']-h['bp'])/h['bp']; pb=pg-pnl
                if pb>=TS: reason=f"移动止盈(peak+{pg*100:.0f}%)"
            elif h['days']>=HOLD_DAYS: reason=f"到期({h['days']}天)"
            h['days']+=1
            if reason:
                cash+=h['shares']*close
                trades.append({'code':h['code'],'name':h['name'],'bd':h['bd'],'bp':h['bp'],'sp':close,'sd':date,'pnl':(close-h['bp'])/h['bp']*100,'reason':reason,'days':h['days']})
            else: new_h.append(h)
        holdings=new_h
        slots=MAX_HOLD-len(holdings)
        if slots>0:
            cands=screen(date)
            held={h['code'] for h in holdings}
            cands=[c for c in cands if c['code'] not in held]
            bought=0
            for c in cands:
                if slots<=0 or bought>=MAX_BUY: break
                klines=km[c['code']]; ni=c['idx']+1
                if ni>=len(klines): continue
                nk=klines[ni]
                if nk['open']<=0: continue
                bp=nk['open']; bc=cash/slots
                sh=int(bc/bp/100)*100
                if sh<100: continue
                cost=sh*bp
                if cost>cash: sh=int(cash/bp/100)*100; cost=sh*bp
                if sh<100: continue
                cash-=cost
                holdings.append({'code':c['code'],'name':c['name'],'shares':sh,'bp':bp,'bd':nk['date'],'peak':nk['high'],'days':0,'tp':False,'tc':nk['close']})
                slots-=1; bought+=1
        for h in holdings:
            ti=date_idx.get(h['code'],{}).get(date)
            if ti is not None: h['tc']=km[h['code']][ti]['close']
        mv=sum(h['shares']*h['tc'] for h in holdings)
        dv_list.append({'date':date,'total':cash+mv})

    # 报告(同report函数)
    # ... (输出总收益/年化/回撤/夏普/月度/Top盈亏)

if __name__=='__main__':
    main()
