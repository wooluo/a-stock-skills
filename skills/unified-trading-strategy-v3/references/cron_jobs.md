# V3策略Cron Job详情

## 台式机(主节点) Job ID

| Job ID | 时间 | 名称 | 模型 |
|--------|------|------|------|
| f56ba3b12940 | 15:10 周一~五 | V3策略每日选股 | glm-5.1 |
| f313409abde2 | 08:30 周一~五 | V3策略早盘买入提醒 | glm-5-turbo |
| 55b8545977af | 09:27 周一~五 | V3策略9:27早盘校正 | glm-5-turbo |
| ff877d9d3922 | 14:40 周一~五 | V3策略14:40尾盘买入提醒 | glm-5-turbo |
| 0fc00d017791 | 22:00 每天 | V3脚本同步T490+VPS | glm-5-turbo |

## T490(<T490-IP>) Job ID

| Job ID | 时间 | 名称 |
|--------|------|------|
| 83ba6d880327 | 15:10 | V3策略每日选股 |
| ccbccd73bc7b | 08:30 | V3策略早盘买入提醒 |
| ce8b929dddd9 | 09:27 | V3策略9:27早盘校正 |
| 386fe3846641 | 14:40 | V3策略14:40尾盘买入提醒 |

注意: T490上hermes不在默认PATH，需 `export PATH=$HOME/.hermes/hermes-agent/venv/bin:$PATH`

## VPS(<VPS-IP>) Job ID

| Job ID | 时间 | 名称 |
|--------|------|------|
| abc7eda8c901 | 15:10 | V3策略每日选股 |
| fde37a2493fb | 08:30 | V3策略早盘买入提醒 |
| af414714cf81 | 09:27 | V3策略9:27早盘校正 |
| 94c49325b768 | 14:40 | V3策略14:40尾盘买入提醒 |

VPS路径: /opt/stock/oddindicators/ (不是 ~/oddindicators/)
VPS SSH: -p <PORT> user@<VPS>

## 15:10 V3每日选股

运行 daily_screen_v3.py:
1. 加载K线缓存(5296只) + 波动率分层 + 基本面
2. 上证4MA过滤(MA5/10/20/60全在上方)
3. 通过→T2评分选股(高波动1023只, 硬过滤+评分)
4. 持仓止盈止损监控(读取position.json)
5. 输出报告 + 保存 v3_latest.json

信号结构:
```json
{
  "date": "2026-06-05",
  "market_ok": false,
  "market_details": "破MA5,MA10,MA20,MA60",
  "market_mas": {"MA5": 4060.47, ...},
  "t2_pick": null,
  "t2_all_sweet": [...],
  "t2_overheated": [...],
  "holdings": [...]
}
```

## 08:30 V3早盘买入提醒

读取 v3_latest.json:
- market_ok=false → "空仓不买"
- market_ok=true + t2_pick → 输出买入价格阈值
  - 正常区间: 价格×0.95 ~ 价格×1.03, 10:30前买
  - 跳空>3%: 价格×1.03以上, 等14:40
  - 跳空<-5%: 价格×0.95以下, 取消

## 09:27 V3早盘校正

运行 morning_check_v3.py:
1. 读取 v3_latest.json
2. 腾讯API获取9:25集合竞价开盘价
3. 计算跳空幅度(gap_pct)
4. 判定: BUY / DEFER / CANCEL
5. 输出基于实际开盘价的风控价格
6. 保存 v3_morning_correction.json

## 14:40 V3尾盘买入提醒

运行 afternoon_check_v3.py:
1. 读取 v3_latest.json + v3_morning_correction.json
2. 腾讯API获取实时行情
3. 根据 morning_action 分支:
   - DEFER: 尾盘买入建议(涨幅>5%放弃)
   - BUY: 盘中走势检查+止损监控
   - CANCEL: 确认不操作
4. 输出基于实际价格的风控价格

## 22:00 V3脚本同步 (仅台式机)

scp同步3个脚本到T490+VPS:
- daily_screen_v3.py
- morning_check_v3.py
- afternoon_check_v3.py

T490: user@<T490-IP>:~/oddindicators/scripts/
VPS: user@<VPS>:/opt/stock/oddindicators/scripts/ (-P <PORT>)

## 远程部署Cron的模式

新增节点时，在目标机器上执行 hermes cron create:
```bash
# T490
ssh t490 'export PATH=$HOME/.hermes/hermes-agent/venv/bin:$PATH && hermes cron create "10 15 * * 1-5" "..." --name "V3策略每日选股" --skill unified-trading-strategy-v3 --deliver origin'

# VPS
ssh -p <PORT> user@<VPS> 'hermes cron create "10 15 * * 1-5" "..." --name "V3策略每日选股" --skill unified-trading-strategy-v3 --deliver origin'
```

注意prompt中的路径要适配节点:
- T490: ~/oddindicators/
- VPS: /opt/stock/oddindicators/
