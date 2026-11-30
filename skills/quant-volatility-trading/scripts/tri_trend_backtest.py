#!/usr/bin/env python3
"""
三趋势策略回测脚本 - 全市场验证版
基于5212只A股 × 2916组参数精细搜索

核心发现: A股上涨趋势中不应主动买入
- 震荡趋势布林低吸是主利润来源
- 下跌趋势超跌反弹是辅利润来源

使用方法:
  cd ~/oddindicators
  env -u http_proxy -u https_proxy python3 /path/to/tri_trend_backtest.py

输出:
  data/tri_trend_v5_fine.json
"""
import json, os, time
from datetime import datetime
from collections import Counter, defaultdict
from itertools import product

KDIR = '~/oddindicators/data/klines_cache'
OUT  = '~/oddindicators/data/tri_trend_v5_fine.json'

def precompute(klines):
    """预计算所有技术指标，避免回测循环中重复计算"""
    n = len(klines)
    C = [k['close'] for k in klines]
    V = [k['volume'] for k in klines]
    M = {}
    for p in (5,10,20,60):
        a = [None]*n
        for i in range(p,n): a[i] = sum(C[i-p:i])/p
        M[p] = a

    BU=[0.0]*n; BM=[0.0]*n; BL=[0.0]*n
    for i in range(20,n):
        c20=C[i-20:i]; m=sum(c20)/20; s=(sum((x-m)**2 for x in c20)/20)**0.5
        BU[i]=m+2*s; BM[i]=m; BL[i]=m-2*s

    R=[50.0]*n
    for i in range(15,n):
        g=l=0
        for j in range(i-14,i):
            d=C[j]-C[j-1]
            if d>0: g+=d
            else: l-=d
        R[i]=100-100/(1+g/l) if l>0 else 100

    VR=[0.0]*n
    for i in range(20,n):
        avg=sum(V[i-20:i])/20
        VR[i]=V[i]/avg if avg>0 else 0

    P=[0.0]*n
    for i in range(1,n): P[i]=(C[i]-C[i-1])/C[i-1]*100

    # 趋势判断: MA5/MA10/MA20/MA60排列
    T=['side']*n
    for i in range(60,n):
        if M[5][i] and M[10][i] and M[20][i] and M[60][i]:
            a,b,c,d = M[5][i],M[10][i],M[20][i],M[60][i]
            if a>b>c>d: T[i]='sup'
            elif a>c>d: T[i]='up'
            elif a<M[10][i]<c<d: T[i]='sdn'
            elif a<c and c<d: T[i]='dn'

    # 3连跌反转检测
    TD=[False]*n
    for i in range(3,n):
        if C[i-3]>C[i-2]>C[i-1]<C[i]: TD[i]=True

    return n,C,P,VR,R,BU,BM,BL,T,TD

def bt(pc, ssl, stp, smh, dsl, dtp, dvr, drsi, sen):
    """单参数组回测"""
    n,C,P,VR,R,BU,BM,BL,T,TD = pc
    pos=None; trades=[]
    for i in range(60,n):
        c=C[i]; t=T[i]
        if not pos:
            # 震荡买入: 布林下轨 + 缩量
            if t=='side':
                bl=BL[i]
                if bl>0 and c<=bl*sen and VR[i]<1.2:
                    pos=('si',c,i,BM[i],BU[i])
            # 下跌买入: 超跌反弹
            elif t in ('dn','sdn'):
                if TD[i] and P[i]>2 and VR[i]>dvr and R[i]<drsi:
                    pos=('dn',c,i,0,0)
        else:
            pnl=(c-pos[1])/pos[1]*100; hd=i-pos[2]
            if pos[0]=='si':
                if pnl<=-ssl: trades.append((round(pnl,2),'stop',hd,'side')); pos=None
                elif pnl>=stp: trades.append((round(pnl,2),'profit',hd,'side')); pos=None
                elif pos[3]>0 and c>=pos[3]*1.005 and pnl>0: trades.append((round(pnl,2),'mid',hd,'side')); pos=None
                elif pos[4]>0 and c>=pos[4]*0.995: trades.append((round(pnl,2),'up',hd,'side')); pos=None
                elif hd>=smh: trades.append((round(pnl,2),'timeout',hd,'side')); pos=None
            elif pos[0]=='dn':
                if pnl<=-dsl: trades.append((round(pnl,2),'stop',hd,'down')); pos=None
                elif pnl>=dtp: trades.append((round(pnl,2),'profit',hd,'down')); pos=None
                elif hd>=5: trades.append((round(pnl,2),'timeout',hd,'down')); pos=None
    return trades

def ev(trades):
    """评估交易结果"""
    if not trades: return None
    pnls=[t[0] for t in trades]; n=len(pnls)
    tot=sum(pnls); w=[p for p in pnls if p>0]; wr=len(w)/n*100
    aw=sum(w)/len(w) if w else 0; lo=[p for p in pnls if p<=0]; al=abs(sum(lo)/len(lo)) if lo else 1
    cum=pk=mdd=0
    for p in pnls: cum+=p; pk=max(pk,cum); mdd=max(mdd,pk-cum)
    mu=sum(pnls)/n; sd=(sum((p-mu)**2 for p in pnls)/n)**0.5
    sh=mu/sd*(252**0.5) if sd>0 else 0
    by={}
    for sn in ('side','down'):
        sp=[t[0] for t in trades if t[3]==sn]
        if sp: sw=[p for p in sp if p>0]; by[sn]={'n':len(sp),'wr':round(len(sw)/len(sp)*100,1),'avg':round(sum(sp)/len(sp),2),'tot':round(sum(sp),1)}
    return {'n':n,'wr':round(wr,1),'tot':round(tot,1),'plr':round(aw/al,2),'mdd':round(mdd,1),'sh':round(sh,3),'by':by}

def main():
    t0=time.time()
    stocks=[]
    for f in os.listdir(KDIR):
        if not f.endswith('.json') or f=='_index.json': continue
        code=f.replace('.json','')
        if code.startswith('sh') or code.startswith('87'): continue
        try:
            with open(os.path.join(KDIR,f)) as fh: d=json.load(fh)
            kl=d.get('klines',[])
            if len(kl)>=100: stocks.append((code,d.get('name',code),precompute(kl[-200:])))
        except: pass
    print(f'📊 {len(stocks)} 只 ({time.time()-t0:.0f}s)', flush=True)

    # 最优参数附近的精细搜索网格
    grid=list(product(
        [4.0,5.0,5.5],              # ssl
        [4.0,5.0,5.5],              # stp
        [8,10,12],                   # smh
        [4.0,5.0],                   # dsl
        [4.0,5.0,6.0],              # dtp
        [1.3,1.5],                   # dvr
        [42,45,48],                  # drsi
        [0.99,1.00,1.01],           # sen
    ))
    print(f'🔢 {len(grid)} 组\n', flush=True)

    results=[]
    for gi,g in enumerate(grid):
        all_t=[]
        for code,nm,pc in stocks: all_t.extend(bt(pc,g[0],g[1],g[2],g[3],g[4],g[5],g[6],g[7]))
        e=ev(all_t)
        if e: r={'ssl':g[0],'stp':g[1],'smh':g[2],'dsl':g[3],'dtp':g[4],'dvr':g[5],'drsi':g[6],'sen':g[7]}; r.update(e); results.append(r)
        if (gi+1)%500==0 or gi==len(grid)-1:
            s=e or {}; print(f'  [{gi+1}/{len(grid)}] sh={s.get("sh",0)} n={s.get("n",0)} wr={s.get("wr",0)} ({time.time()-t0:.0f}s)', flush=True)

    ranked=sorted(results, key=lambda x:x.get('sh',-999), reverse=True)
    for i,r in enumerate(ranked[:5],1):
        print(f'  #{i}: SSL={r["ssl"]} STP={r["stp"]} SMH={r["smh"]} DSL={r["dsl"]} DTP={r["dtp"]} Sharpe={r["sh"]} WR={r["wr"]}%', flush=True)

    if ranked:
        b=ranked[0]
        out={'date':datetime.now().isoformat(),'stocks':len(stocks),'version':'v5-fine',
             'best':{k:b[k] for k in b if k!='by'},'by_strategy':b.get('by',{}),
             'top20':[{k:r[k] for k in r if k!='by'} for r in ranked[:20]]}
        with open(OUT,'w') as f: json.dump(out,f,ensure_ascii=False,indent=2)
        print(f'✅ ({time.time()-t0:.0f}s)', flush=True)

if __name__=='__main__': main()
