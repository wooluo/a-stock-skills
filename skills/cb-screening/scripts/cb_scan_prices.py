#!/usr/bin/env python3
"""Step 1: 扫描全量可转债价格（腾讯API暴力扫描）
输出JSON到stdout: {"total":N, "low":[...], "ultra":[...]}
"""
import json, urllib.request, re, sys

all_codes = []
for p in ['127','128']:
    for i in range(1,500):
        all_codes.append(f'sz{p}{i:03d}')
for p in ['110','111','113']:
    for i in range(1,500):
        all_codes.append(f'sh{p}{i:03d}')

print(f"扫描{len(all_codes)}个代码...", file=sys.stderr)
found = []
batch_size = 200
for start in range(0, len(all_codes), batch_size):
    batch = all_codes[start:start+batch_size]
    query = ','.join(batch)
    url = f'https://qt.gtimg.cn/q={query}'
    try:
        req = urllib.request.Request(url)
        req.add_header('User-Agent','Mozilla/5.0')
        resp = urllib.request.urlopen(req, timeout=10)
        raw = resp.read().decode('gbk','ignore')
        for line in raw.strip().split(';'):
            line = line.strip()
            if not line or '=' not in line: continue
            m = re.search(r'"(.+)"', line)
            if not m: continue
            parts = m.group(1).split('~')
            if len(parts) < 4: continue
            name = parts[1]
            code = parts[2]
            price_str = parts[3]
            if '转债' in name or '转2' in name or '转03' in name:
                try:
                    price = float(price_str)
                    if price > 50:
                        found.append({'code':code,'name':name,'price':price})
                except: pass
    except Exception as e:
        pass

found.sort(key=lambda x:x['price'])
low = [x for x in found if x['price'] <= 130]
ultra = [x for x in found if x['price'] <= 115]

print(f"找到可转债: {len(found)}只, 价格<=130: {len(low)}只", file=sys.stderr)
output = {'low': low, 'ultra': ultra, 'total': len(found)}
print(json.dumps(output, ensure_ascii=False))
