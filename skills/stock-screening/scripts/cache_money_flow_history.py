#!/usr/bin/env python3
"""补全全量A股历史资金流向（东财API）
输出: data/money_flow_history/{code}.json
格式: [{date, main_in, main_out, main_net, super_net, big_net, main_pct, super_pct, big_pct}]

⚠️ 严重限流：20并发5000只会触发IP封禁！建议并发≤3，每只间隔1秒，或分批（每天500只）
"""
import json, os, sys, time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

KLINES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'klines_cache')
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'money_flow_history')
START = '20250601'  # 多取半年用于MA
END = '20260522'

os.makedirs(OUT_DIR, exist_ok=True)

def get_secid(code):
    """判断沪深市场"""
    if code.startswith(('6', '9', '5')):
        return f'1.{code}'
    elif code.startswith(('0', '1', '2', '3')):
        return f'0.{code}'
    elif code.startswith(('8', '4')):
        return f'0.{code}'
    return f'0.{code}'

def fetch_one(code):
    """获取单只股票历史资金流向"""
    out_file = os.path.join(OUT_DIR, f'{code}.json')
    if os.path.exists(out_file):
        try:
            with open(out_file) as f:
                existing = json.load(f)
            if len(existing) >= 200:
                return code, 'skip', len(existing)
        except:
            pass
    
    secid = get_secid(code)
    url = 'https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get'
    params = {
        'lmt': 0, 'klt': 101, 'secid': secid,
        'fields1': 'f1,f2,f3,f7',
        'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65',
        'beg': START, 'end': END,
    }
    
    try:
        r = requests.get(url, params=params, timeout=15)
        d = r.json()
        klines = d.get('data', {}).get('klines', [])
        if not klines:
            return code, 'empty', 0
        
        result = []
        for line in klines:
            parts = line.split(',')
            if len(parts) < 9:
                continue
            result.append({
                'date': parts[0],
                'main_in': float(parts[1]),
                'main_out': float(parts[2]),
                'main_net': float(parts[3]),
                'super_net': float(parts[4]),
                'big_net': float(parts[5]),
                'main_pct': float(parts[6]),
                'super_pct': float(parts[7]),
                'big_pct': float(parts[8]),
            })
        
        with open(out_file, 'w') as f:
            json.dump(result, f, ensure_ascii=False)
        return code, 'ok', len(result)
    except Exception as e:
        return code, f'err:{e}', 0

def main():
    codes = []
    for f in sorted(os.listdir(KLINES_DIR)):
        if not f.endswith('.json') or not f[:6].isdigit():
            continue
        code = f[:6]
        if code.startswith(('399', '8', '920', '4')):
            continue
        codes.append(code)
    
    print(f"📊 全量资金流向补全: {len(codes)}只")
    print(f"   数据源: 东财API | 区间: {START}~{END}")
    
    # ⚠️ 限流安全：最多3并发
    MAX_WORKERS = 3
    
    t0 = time.time()
    done = 0
    ok = 0
    skip = 0
    fail = 0
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(fetch_one, code): code for code in codes}
        for future in as_completed(futures):
            code, status, count = future.result()
            done += 1
            if status == 'ok':
                ok += 1
            elif status == 'skip':
                skip += 1
            else:
                fail += 1
            
            if done % 200 == 0 or done == len(codes):
                elapsed = time.time() - t0
                eta = (len(codes) - done) / (done / elapsed) if done > 0 else 0
                print(f"  {done}/{len(codes)} 新{ok} 跳{skip} 错{fail} {elapsed:.0f}s ETA:{eta:.0f}s")
    
    elapsed = time.time() - t0
    print(f"\n✅ 完成: 新获取{ok} 跳过{skip} 失败{fail} 耗时{elapsed:.0f}s")

if __name__ == '__main__':
    main()
