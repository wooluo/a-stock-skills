#!/usr/bin/env python3
"""
散户出逃+主力吸筹 盘感筛选器
基于用户盘感的三重验证系统：散户出逃 → 主力流入 → 增仓占比
数据源：thsdk wencai_nlp（唯一能同时拿到散户+主力数据的源）
"""
import sys, json, os, datetime

sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.12/site-packages"))
sys.path.insert(0, os.path.expanduser("~/.openclaw/workspace"))

DATA_DIR = "/home/wooluo/oddindicators/data"

def score_retail_flee(retail_pct):
    """散户出逃评分 (0-25)"""
    if retail_pct <= -50:
        return 25, "重度出逃🔥"
    elif retail_pct <= -30:
        return 20, "中度出逃✅"
    elif retail_pct <= -10:
        return 15, "轻度出逃"
    elif retail_pct <= -5:
        return 10, "微幅出逃"
    elif retail_pct < 0:
        return 5, "微量出逃"
    return 0, "散户未减"

def score_main_net_inflow(net_inflow):
    """主力净流入评分 (0-30)"""
    if net_inflow >= 10e8:
        return 30, f"{net_inflow/1e8:.1f}亿🔥🔥"
    elif net_inflow >= 5e8:
        return 25, f"{net_inflow/1e8:.1f}亿🔥"
    elif net_inflow >= 2e8:
        return 20, f"{net_inflow/1e8:.1f}亿"
    elif net_inflow >= 1e8:
        return 15, f"{net_inflow/1e8:.1f}亿"
    elif net_inflow >= 0.5e8:
        return 10, f"{net_inflow/1e8:.1f}亿"
    return 5, f"{net_inflow/1e8:.1f}亿"

def score_buy_ratio(ratio):
    """主力买入占比评分 (0-25)"""
    if ratio >= 0.67:
        return 25, f"{ratio*100:.0f}%🔥🔥🔥"
    elif ratio >= 0.50:
        return 20, f"{ratio*100:.0f}%🔥"
    elif ratio >= 0.40:
        return 15, f"{ratio*100:.0f}%"
    elif ratio >= 0.33:
        return 10, f"{ratio*100:.0f}%"
    return 0, f"{ratio*100:.0f}%"

def score_increase_ratio(pct):
    """主力增仓占比评分 (0-20)"""
    if pct >= 10:
        return 20, f"{pct:.1f}%🔥🔥🔥"
    elif pct >= 8:
        return 15, f"{pct:.1f}%🔥"
    elif pct >= 5:
        return 10, f"{pct:.1f}%"
    return 5, f"{pct:.1f}%"

def get_grade(total):
    if total >= 80:
        return "S级", "🔥🔥🔥"
    elif total >= 60:
        return "A级", "🔥🔥"
    elif total >= 40:
        return "B级", "🔥"
    return "C级", ""

def main():
    from thsdk import THS
    ths = THS()
    r = ths.connect()
    if not r.success:
        print(f"THS连接失败: {r.error}")
        print("此筛选器依赖THS，请在交易时段重试")
        return []

    today = datetime.date.today().strftime("%Y%m%d")

    # Step 1: 批量初筛
    print(f"🔍 Step 1: 批量初筛散户出逃+主力流入...")
    resp = ths.wencai_nlp(
        '散户数量连续减少且主力净流入大于5000万，A股，非ST，非停牌，非新股，非北交所，按主力增仓占比排序，前50只'
    )

    if not resp.success or not resp.data:
        print(f"问财查询失败: {resp.error}")
        ths.disconnect()
        return []

    print(f"  初筛命中: {len(resp.data)}只")

    candidates = []
    for item in resp.data:
        code_raw = item.get('股票代码', '')
        code = code_raw.replace('.SZ','').replace('.SH','')
        name = item.get('股票简称', '')
        close = float(item.get('最新价', 0))
        pct = float(item.get('最新涨跌幅', 0))

        # 排除科创板
        if code.startswith('688'):
            continue

        # 解析散户数量（取最近一天）
        retail_pcts = []
        for k, v in item.items():
            if 'dde散户数量环比增长' in k and v is not None:
                try:
                    retail_pcts.append(float(v))
                except:
                    pass
        latest_retail = retail_pcts[-1] if retail_pcts else 0

        # 解析主力资金流向
        main_net = 0
        for k, v in item.items():
            if '主力资金流向' in k and '排名' not in k and v is not None:
                try:
                    main_net = float(v)
                except:
                    pass

        # 解析主力增仓占比（排除"排名"字段）
        increase_pct = 0
        for k, v in item.items():
            if '主力增仓占比' in k and '排名' not in k and v is not None:
                try:
                    val = float(v)
                    if val < 100:  # 正常百分比，排除排名基数5524之类
                        increase_pct = val
                except:
                    pass

        if main_net <= 0 or latest_retail >= 0:
            continue

        candidates.append({
            'code': code,
            'name': name,
            'close': close,
            'pct': pct,
            'retail_pct': latest_retail,
            'main_net': main_net,
            'increase_pct': increase_pct,
            'main_buy': 0,  # 后续补充
            'buy_ratio': 0,
        })

    print(f"  有效候选: {len(candidates)}只")

    # Step 2: 逐只评分（不含买入占比，等Step 3补充）
    for c in candidates:
        c['retail_score'], c['retail_label'] = score_retail_flee(c['retail_pct'])
        c['net_score'], c['net_label'] = score_main_net_inflow(c['main_net'])
        c['increase_score'], c['increase_label'] = score_increase_ratio(c['increase_pct'])

    # Step 3: TOP 15个股深挖，获取主力买入金额
    candidates.sort(key=lambda x: x['retail_score'] + x['net_score'] + x['increase_score'], reverse=True)
    top15 = candidates[:15]

    print(f"\n🔍 Step 3: 深挖TOP15主力买入金额...")
    import time
    for c in top15:
        time.sleep(0.5)
        resp2 = ths.wencai_nlp(f"{c['name']} 主力买入金额 dde大单净额")
        if resp2.success and resp2.data:
            for item2 in resp2.data:
                for k, v in item2.items():
                    if '主力买入金额' in k and v:
                        try:
                            c['main_buy'] = float(v)
                        except:
                            pass
                break

        # 计算买入占比
        if c['main_buy'] > 0 and c['main_net'] > 0:
            main_sell = c['main_buy'] - c['main_net']
            total_flow = c['main_buy'] + main_sell
            c['buy_ratio'] = c['main_buy'] / total_flow if total_flow > 0 else 0

        c['buy_score'], c['buy_label'] = score_buy_ratio(c['buy_ratio'])
        c['total_score'] = c['retail_score'] + c['net_score'] + c['buy_score'] + c['increase_score']
        c['grade'], c['grade_icon'] = get_grade(c['total_score'])

    # 对没深挖的也计算总分
    for c in candidates:
        if 'total_score' not in c:
            c['buy_score'] = 0
            c['buy_label'] = '未查'
            c['total_score'] = c['retail_score'] + c['net_score'] + c['buy_score'] + c['increase_score']
            c['grade'], c['grade_icon'] = get_grade(c['total_score'])

    ths.disconnect()

    # 最终排序
    candidates.sort(key=lambda x: x['total_score'], reverse=True)

    # 输出
    print(f"\n{'='*100}")
    print(f"🔥 盘感买入推荐 ({today})")
    print(f"{'='*100}")
    print(f"{'评级':<10} {'名称':<8} {'代码':<8} {'现价':>7} {'涨跌%':>7} {'散户出逃':>10} {'主力流入':>10} {'买入占比':>8} {'增仓占比':>10} {'总分':>4}")
    print('-'*100)

    for c in candidates[:20]:
        print(f"{c['grade']}{c['grade_icon']:<5} {c['name']:<8} {c['code']:<8} {c['close']:>7.2f} {c['pct']:>+7.2f}% {c['retail_label']:>10} {c['net_label']:>10} {c.get('buy_label','?'):>8} {c['increase_label']:>10} {c['total_score']:>4}")

    # S级和A级重点
    top_stocks = [c for c in candidates if c['total_score'] >= 60]
    if top_stocks:
        print(f"\n⭐ 重点关注 (A级以上):")
        for c in top_stocks:
            print(f"  {c['grade']} {c['name']}({c['code']}) 现价:{c['close']} | 散户:{c['retail_pct']:+.0f}% | 主力净流入:{c['main_net']/1e8:.1f}亿 | 增仓:{c['increase_pct']:.1f}% | 总分:{c['total_score']}")

    # 保存结果
    output = {
        'date': today,
        'generated_at': datetime.datetime.now().isoformat(),
        'count': len(candidates),
        'stocks': candidates,
    }
    output_path = f"{DATA_DIR}/retail_flee_screener.json"
    with open(output_path, 'w') as f:
        json.dump(output, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 已保存到 {output_path}")

    return candidates

if __name__ == '__main__':
    main()
