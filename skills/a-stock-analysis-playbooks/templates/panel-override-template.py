# -*- coding: utf-8 -*-
"""panel.json 评委全字段覆盖模板（UZI deep-analysis 管线）

用法:
    cd <deep-analysis>/scripts
    python3 panel-override-template.py <ticker>          # 如 600498.SH

要点（600498 实战教训）:
- 报告模板 lib/report/panel_cards.py 渲染 comment(💬金句)/verdict(▸判决)/
  ideal_price 等字段。只覆盖 signal/score/headline/reasoning 四件套会产出
  "半新半旧"评委卡——reasoning 新、金句判决旧。
- role-play 前先按 §8 审计骨架: 人设矛盾/事实错误/未渲染f-string/射程误杀。
"""
import json
import sys
from pathlib import Path

TICKER = sys.argv[1] if len(sys.argv) > 1 else "600498.SH"
C = Path(f".cache/{TICKER}")
panel = json.loads((C / "panel.json").read_text())

# key = panel.json 里的评委 name（先读 panel 确认精确名称）
JUDGES = {
    # "章盟主": {
    #     "signal": "neutral",            # bullish | neutral | bearish
    #     "score": 55,
    #     "headline": "大票趋势未确认,等放量过前高再说",
    #     "reasoning": "543亿流通盘是我喜欢的战场,板块也是主线。但价格还在MA60下方,头顶双均线压制。纪律:放量突破前高才上车。",
    #     "comment": "放不过前高,一切免谈;放过去了,随便我玩。",   # 💬金句,他的口吻
    #     "verdict": "观望 · 等突破确认",                          # ▸判决
    #     "ideal_price": 43.6,                                    # 🎯理想买价(可选)
    # },
    # "吉姆·查诺斯": {...},
    # "冯柳": {...},
}

n = 0
for p in panel.get("investors", []):
    f = JUDGES.get(p.get("name", ""))
    if f:
        p.update(f)
        n += 1
panel["agent_reviewed"] = True
(C / "panel.json").write_text(json.dumps(panel, ensure_ascii=False))

from collections import Counter
cnt = Counter(p.get("signal") for p in panel["investors"]
              if p.get("signal") not in (None, "skip"))
print(f"patched {n}/{len(JUDGES)} judges · 覆盖后分布: {dict(cnt)}")
print("→ 下一步: 补 agent_analysis.json(dim_commentary 写满20维) 后重跑 stage2,"
      "再 grep standalone HTML 验证金句已渲染")
