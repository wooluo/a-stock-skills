# A股数据源陷阱速查

## quant_engine.py — 纯函数库，无CLI入口
`~/oddindicators/scripts/quant_engine.py` 是纯Python函数库（MA/EMA/MACD/KDJ/RSI/BOLL/ATR），被其他脚本import使用。**不能**直接 `python3 quant_engine.py 002272` 运行，无输出无报错。

## quant_models.py — 用标志不用位置参数
```bash
# ❌ 错误
python3 quant_models.py 002272 --days 120

# ✅ 正确
python3 quant_models.py --code 002272 --name 川润股份
```
内部通过akshare拉取250天K线，`--days`参数不存在。

## 东财API数值单位：多数字段需÷100
`push2.eastmoney.com/api/qt/stock/get` 返回的字段如f43(现价)、f170(涨幅%)等是**分**单位，必须除以100。
- f43=2288 → 22.88元
- f170=-235 → -2.35%
- f168=1220 → 12.20%
- f50=67 → 0.67

但f277(5日涨幅)、f278(3日涨幅)返回的是**垃圾值**（如484877300.0），除以100后仍然是天文数字。不要使用这两个字段。

## 东财资金流向API — 仅返回1日
`push2.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=5` 实际只返回1天数据，无论`lmt`设多少。这是接口限制，不是bug。

## thsdk接口 — 可能静默返回空
`thsdk get "主力资金流入流出排名" --code 002272` 和 `thsdk get "散户数量" --code 002272` 可能返回空字符串（无报错）。需要用 `bash -i -c 'source ~/.bashrc && thsdk ...'` 加载环境变量。即使正确加载也可能空返回。

## 腾讯行情API — 可靠备选
`qt.gtimg.cn/q=sz{CODE}` 返回GBK编码，字段用`~`分隔：
- fields[3]=现价, fields[4]=昨收, fields[32]=涨幅%
- 直接可用，无需除以100
- 编码：`resp.read().decode('gbk')`

## GLM模型选择 — GLM-5-Turbo不支持structured output
- GLM-5-Turbo：Stage1推理OK，但**Stage2 JSON输出失败**（返回纯文本，validation_error）
- GLM-5.2：JSON输出稳定，但thinking模式60-90秒
- **极速版用GLM-5.2 + `thinking=disabled`**：20秒，JSON稳定
- 不要用GLM-5-Turbo做任何需要JSON输出的任务

## vision_analyze — GLM-5V-Turbo未开放
智谱GLM-5V-Turbo视觉模型当前返回429("当前订阅套餐暂未开放GLM-5V-Turbo权限")，无法用于K线图/截图分析。发送图片让用户自行查看。

## send_message — 需指定target
`send_message(action='send', message='...')` 不指定target会报错。需要先 `send_message(action='list')` 获取可用target，然后 `target='telegram:Chat Name'` 发送。

## 东财资金流向 — 主力净流入拆分
资金流向字段含义（kline格式）：
- 字段[1]: 主力净流入（大单+超大单）
- 字段[2]: 小单净流入
- 字段[3]: 中单净流入
- 字段[4]: 大单净流入（500万+）
- 字段[5]: 超大单净流入（1亿+）
- 字段[6]: 主力净流入占比

注意：超大单净流入为正但大单净流入为负 = 机构吸筹散户出货的分歧信号。
