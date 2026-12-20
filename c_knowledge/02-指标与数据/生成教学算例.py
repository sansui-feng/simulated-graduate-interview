"""Generate reproducible, explicitly simulated finance teaching examples."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "DejaVu Sans"], "axes.unicode_minus": False})


def export(name, data, x, fields, unit):
    data["资料类型"] = "教学模拟"
    data.to_csv(ROOT / "历史数据" / f"教学模拟_{name}.csv", index=False, encoding="utf-8-sig")
    figure, axis = plt.subplots(figsize=(8.7, 4.6))
    for field in fields:
        axis.plot(data[x], data[field], marker="o", markersize=3, label=field)
    axis.set(title=f"{name}（教学模拟）", xlabel=x, ylabel=unit)
    axis.grid(axis="y", alpha=.2)
    axis.legend(frameon=False)
    figure.tight_layout()
    figure.savefig(ROOT / "图表" / f"教学模拟_{name}.png", dpi=145)
    plt.close(figure)


def fv_bond(rate):
    flows = (4, 4, 4, 4, 104)
    pv = [flow / (1 + rate)**year for year, flow in enumerate(flows, 1)]
    price = sum(pv)
    duration = sum(year * cash for year, cash in enumerate(pv, 1)) / price / (1 + rate)
    convexity = sum(year * (year + 1) * cash for year, cash in enumerate(pv, 1)) / price / (1 + rate)**2
    return price, duration, convexity


rates = [number / 1000 for number in range(20, 81, 5)]
base, duration, convexity = fv_bond(.04)
bond = pd.DataFrame([(100*r, *fv_bond(r), base*(1-duration*(r-.04)+.5*convexity*(r-.04)**2)) for r in rates],
                    columns=["年化到期收益率_%", "债券现值", "修正久期_年", "凸性_年平方", "久期凸性近似价格"])
export("债券定价与久期凸性", bond, "年化到期收益率_%", ["债券现值", "久期凸性近似价格"], "元")

cash = [100*(1.05)**year for year in range(5)]
dcf = pd.DataFrame([(100*r, sum(value/(1+r)**t for t,value in enumerate(cash,1)),
                     cash[-1]*1.02/(r-.02)/(1+r)**5) for r in rates if r > .02],
                   columns=["WACC_%", "五年现金流现值", "终值现值"])
dcf["企业价值"] = dcf["五年现金流现值"] + dcf["终值现值"]
export("贴现现金流敏感性", dcf, "WACC_%", ["五年现金流现值", "终值现值", "企业价值"], "模拟金额")

options = pd.DataFrame([(spot, max(spot-100,0), max(100-spot,0)) for spot in range(70,131,5)],
                       columns=["标的到期价", "看涨期权到期支付", "看跌期权到期支付"])
options["看涨减看跌"] = options["看涨期权到期支付"] - options["看跌期权到期支付"]
options["标的减行权价"] = options["标的到期价"] - 100
assert options["看涨减看跌"].equals(options["标的减行权价"])
export("期权平价的到期支付", options, "标的到期价", ["看涨期权到期支付", "看跌期权到期支付", "看涨减看跌"], "元")

policy = pd.DataFrame({"相对期": [-3,-2,-1,0,1,2], "处理组": [87,90,93,101,107,113], "比较组": [78,81,84,87,90,93]})
policy["两组差"] = policy["处理组"] - policy["比较组"]
policy["相对基期的双重差分"] = policy["两组差"] - policy.loc[policy["相对期"] == -1, "两组差"].iloc[0]
export("政策效果的双重差分", policy, "相对期", ["处理组", "比较组"], "模拟指标")

hedge = pd.DataFrame({"价格冲击_%": [-20,-10,0,10,20]})
hedge["现货损益"] = 100_000 * hedge["价格冲击_%"] / 100
hedge["期货损益"] = -80_000 * hedge["价格冲击_%"] / 100
hedge["套保后损益"] = hedge["现货损益"] + hedge["期货损益"]
export("套保比率的损益情景", hedge, "价格冲击_%", ["现货损益", "套保后损益"], "模拟金额")
