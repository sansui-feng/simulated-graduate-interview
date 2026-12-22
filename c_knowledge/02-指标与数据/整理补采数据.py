"""Convert public source downloads into comparable local CSVs and charts."""
import argparse
import json
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "历史数据"
PLOTS = ROOT / "图表"
START = "2021-01-01"
END = "2026-12-17"
NBS = "https://data.stats.gov.cn/dg/website/page.html"
BOND = "https://yield.chinabond.com.cn/cbweb-pbc-web/pbc/historyQuery"
plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "DejaVu Sans"], "axes.unicode_minus": False})


def plot(name, frame, date, fields, unit, note, reference=None, *, end=END):
    frame = frame.copy()
    frame[date] = pd.to_datetime(frame[date], format="mixed")
    frame = frame.loc[frame[date].between(START, end)].sort_values(date)
    fig, axis = plt.subplots(figsize=(9.4, 4.7))
    for field, label in fields:
        values = pd.to_numeric(frame[field], errors="coerce")
        if not values.notna().any():
            raise ValueError(f"{name}没有可绘制的 {field}")
        marker = "o" if values.notna().sum() < 30 else None
        axis.plot(frame[date], values, label=label, linewidth=1.45, marker=marker, markersize=3)
    if reference is not None:
        axis.axhline(reference, linestyle="--", linewidth=.7, color="#777")
    axis.set(title=name, ylabel=unit)
    ticks = mdates.AutoDateLocator(minticks=4, maxticks=8)
    axis.xaxis.set_major_locator(ticks)
    axis.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ticks))
    axis.grid(axis="y", alpha=.22)
    if len(fields) > 1:
        axis.legend(frameon=False)
    fig.text(.10, .015, note, fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.savefig(PLOTS / f"{name}.png", dpi=145)
    plt.close(fig)


def save(name, frame, date, fields, unit, source, note):
    frame = frame.copy()
    frame[date] = pd.to_datetime(frame[date], format="mixed")
    frame = frame.loc[frame[date].between(START, END)].sort_values(date)
    if frame.empty or frame[date].duplicated().any():
        raise ValueError(f"{name}为空或日期重复")
    frame["单位"] = unit
    frame["来源"] = source
    frame.to_csv(HISTORY / f"{name}.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    plot(name, frame, date, fields, unit, note)


def nbs_charts():
    for path in sorted(HISTORY.glob("*_国家统计局.csv")):
        data = pd.read_csv(path)
        name = path.stem.removesuffix("_国家统计局")
        ref = 50 if ("PMI" in name or "商务活动指数" in name) else None
        plot(name, data, "日期", [("值", name)], data.iloc[0]["单位"], "来源：国家统计局。具体指标编码、发布库原值和统计期见 CSV。", ref)
    fields = ["中国制造业PMI", "中国制造业PMI新订单", "中国非制造业商务活动指数", "中国综合PMI产出指数"]
    panel = pd.concat([pd.read_csv(HISTORY / f"{name}_国家统计局.csv").set_index("日期")["值"].rename(name) for name in fields], axis=1)
    plot("中国PMI与主要分项", panel.reset_index(), "日期", [(name, name) for name in fields], "%", "来源：国家统计局。虚线为50。", 50)


def public_sources(folder):
    vix = pd.read_csv(folder / "vix.raw").rename(columns={"DATE": "观察日期", "CLOSE": "收盘"})
    save("美国VIX隐含波动率指数", vix[["观察日期", "收盘"]], "观察日期", [("收盘", "VIX")], "指数点",
         "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", "来源：Cboe。VIX采用标普500指数期权，反映约30天预期波动。")

    ecb = pd.read_csv(folder / "ecb.raw")[["TIME_PERIOD", "OBS_VALUE"]].rename(columns={"TIME_PERIOD": "调整日期", "OBS_VALUE": "存款便利利率"})
    save("欧洲央行存款便利利率调整", ecb, "调整日期", [("存款便利利率", "存款便利利率")], "%",
         "https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.DFR.LEV", "来源：欧洲央行。记录利率发生变化的日期，图中区间仅连接观察点。")

    fx = pd.read_csv(folder / "ecbxr.raw")[["TIME_PERIOD", "OBS_VALUE"]].rename(columns={"TIME_PERIOD": "观察日期", "OBS_VALUE": "参考汇率"})
    save("欧洲央行欧元兑人民币参考汇率", fx, "观察日期", [("参考汇率", "人民币/欧元")], "人民币元/欧元",
         "https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.CNY.EUR.SP00.A", "来源：欧洲央行。参考汇率的口径和发布时间以欧洲央行说明为准。")

    hicp = json.loads((folder / "eurcpi.raw").read_text(encoding="utf-8"))
    euro = pd.DataFrame([(p + "-01", hicp["value"][str(i)]) for p, i in hicp["dimension"]["time"]["category"]["index"].items() if str(i) in hicp["value"]],
                        columns=["统计月", "HICP同比"])
    save("欧元区HICP同比_EA20", euro, "统计月", [("HICP同比", "HICP同比")], "%",
         "https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_manr/default/table", "来源：Eurostat，欧元区20国旧表覆盖2021—2025年。")
    hicp_new = json.loads((folder / "hicp_ea21.raw").read_text(encoding="utf-8"))
    assert hicp_new["size"][:-1] == [1, 1, 1, 1] and "EA21" in hicp_new["dimension"]["geo"]["category"]["index"]
    new = pd.DataFrame([(p + "-01", hicp_new["value"][str(i)]) for p, i in hicp_new["dimension"]["time"]["category"]["index"].items() if str(i) in hicp_new["value"]],
                       columns=["统计月", "HICP同比"])
    save("欧元区HICP同比_EA21", new, "统计月", [("HICP同比", "HICP同比")], "%",
         "https://ec.europa.eu/eurostat/databrowser/product/page/PRC_HICP_MINR",
         "来源：Eurostat，2026年起欧元区21国，ECOICOP第2版。")

    bls = json.loads((folder / "bls.raw").read_text(encoding="utf-8"))
    if bls["status"] != "REQUEST_SUCCEEDED":
        raise ValueError(bls["status"])
    catalog = {
        "CUSR0000SA0": ("美国CPI季调", "1982—1984=100"),
        "CUSR0000SA0L1E": ("美国核心CPI季调", "1982—1984=100"),
        "LNS14000000": ("美国失业率季调", "%"),
    }
    for item in bls["Results"]["series"]:
        code = item["seriesID"]
        name, unit = catalog[code]
        rows = [(f"{row['year']}-{row['period'][1:]}-01", float(row["value"])) for row in item["data"] if row["period"].startswith("M") and row["period"] != "M13" and row["value"] != "-"]
        frame = pd.DataFrame(rows, columns=["统计月", "值"])
        save(name, frame, "统计月", [("值", name)], unit, f"https://data.bls.gov/timeseries/{code}", "来源：美国劳工统计局。按观察月记录，数据库版本以采集日为准。")
        if code.startswith("CU"):
            index = frame.set_index(pd.to_datetime(frame["统计月"]))["值"].sort_index().asfreq("MS")
            growth = index.div(index.shift(12)).sub(1).mul(100).dropna().rename("同比").reset_index()
            save(name + "同比", growth, "统计月", [("同比", "同比")], "%", f"https://data.bls.gov/timeseries/{code}", "由BLS季调指数计算同比。")

    ny = json.loads((folder / "nyfed.raw").read_text(encoding="utf-8"))
    rates = pd.DataFrame(ny["refRates"]).rename(columns={"effectiveDate": "观察日期", "percentRate": "有效联邦基金利率"})
    save("美国有效联邦基金利率", rates[["观察日期", "有效联邦基金利率"]], "观察日期", [("有效联邦基金利率", "EFFR")], "%",
         "https://www.newyorkfed.org/markets/reference-rates/effr", "来源：纽约联储。图为有效利率，联邦公开市场委员会另行发布目标区间。")

    bop = pd.read_excel(BytesIO((folder / "safe.raw").read_bytes()), sheet_name="季度BOP（美元）", header=None)
    periods = bop.iloc[3]
    records = {}
    for pattern, label in [(r"^\s*1[.．]\s*经常账户", "经常账户"), (r"^\s*2[.．]\s*资本和金融账户", "资本和金融账户")]:
        values = bop.loc[bop[0].astype(str).str.match(pattern)]
        if len(values) != 1:
            raise ValueError(f"外汇局表中未唯一识别{label}")
        records[label] = {str(period): values.iloc[0, i] for i, period in periods.items() if str(period)[-2:-1] == "Q"}
    quarterly = pd.DataFrame(records)
    quarterly.index.name = "统计季度"
    quarterly = quarterly.reset_index()
    quarterly["日期"] = pd.PeriodIndex(quarterly["统计季度"], freq="Q").start_time
    save("中国国际收支平衡表_季度BPM6", quarterly, "日期", [(name, name) for name in records], "亿美元",
         "https://www.safe.gov.cn/safe/2019/0627/13519.html", "来源：国家外汇管理局，2026-09-29期历史表。")

    vintage_url = "https://www.bea.gov/sites/default/files/2026-11/gdp-gdi-vintage-history.xlsx"
    vintage = pd.read_excel(BytesIO((folder / "bea_vintage.raw").read_bytes()), sheet_name="Vintage History", header=None)
    vintage.columns = ["统计季度", "数据版本", "名义GDP_十亿美元", "名义GDI_十亿美元", "实际GDP季环比年化", "实际GDI季环比年化", "发布日期原文"]
    vintage["统计季度"] = vintage["统计季度"].where(vintage["统计季度"].astype(str).str.fullmatch(r"\d{4}Q[1-4]")).ffill()
    vintage["实际GDP季环比年化"] = pd.to_numeric(vintage["实际GDP季环比年化"], errors="coerce")
    vintage = vintage.dropna(subset=["统计季度", "实际GDP季环比年化"]).copy()
    vintage = vintage[vintage["统计季度"].ge("2021Q1")]
    vintage["发布日期"] = pd.to_datetime(vintage["发布日期原文"].str.extract(r"([A-Za-z]+ \d+, \d{4})")[0], format="mixed", errors="coerce")
    vintage = vintage.loc[vintage["发布日期"].le(END)].copy()
    vintage["来源"] = vintage_url
    vintage.to_csv(HISTORY / "美国季度GDP历次估计_BEA.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    latest = vintage.sort_values("发布日期").groupby("统计季度", as_index=True).last()[["实际GDP季环比年化"]]
    initial = vintage.loc[vintage["数据版本"].isin(["Advance", "Initial"])].set_index("统计季度")[
        ["实际GDP季环比年化", "发布日期", "数据版本"]
    ].rename(columns={"实际GDP季环比年化": "初值", "发布日期": "初值发布日期", "数据版本": "初值版本"})
    combined = latest.join(initial).reset_index()
    combined["日期"] = pd.PeriodIndex(combined["统计季度"], freq="Q").start_time
    save("美国实际GDP增速_初值与最新值", combined, "日期", [("实际GDP季环比年化", "最新估计"), ("初值", "初步估计")], "%",
         vintage_url, "来源：美国经济分析局。实际GDP季环比、季节调整年率。")
    forecasts = pd.read_excel(BytesIO((folder / "spf_growth.raw").read_bytes()), sheet_name="RGDP")
    forecasts["统计季度"] = forecasts["YEAR"].astype(int).astype(str) + "Q" + forecasts["QUARTER"].astype(int).astype(str)
    forecasts = forecasts[["统计季度", "drgdp2"]].rename(columns={"drgdp2": "本季调查预期"})
    comparison = forecasts.merge(initial, left_on="统计季度", right_index=True, how="left", validate="one_to_one")
    comparison["日期"] = pd.PeriodIndex(comparison["统计季度"], freq="Q").start_time
    comparison["初值减预期_百分点"] = (comparison["初值"] - comparison["本季调查预期"]).round(4)
    comparison["实际初值来源"] = vintage_url
    save("美国实际GDP调查预期与初值", comparison, "日期", [("本季调查预期", "本季调查预期"), ("初值", "BEA初步估计")], "%",
         "https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/median-forecasts",
         "费城联储SPF在当季的预测与BEA初值，均为实际GDP季环比年率。2026Q4只有预测值。")


def fx_quote_snapshot(folder):
    source = "https://www.chinamoney.com.cn/chinese/mkdatapfx/"
    spot = pd.read_csv(folder / "fx_spot_quote.csv")
    spot["采集日期"] = END
    spot["来源"] = source
    spot.to_csv(HISTORY / "人民币外汇即期双边报价_快照.csv", index=False, encoding="utf-8-sig")

    swap = pd.read_csv(folder / "fx_swap_quote.csv")
    points = swap.set_index("货币对").stack().rename("原始双边报价").rename_axis(["货币对", "期限"]).reset_index()
    sides = points["原始双边报价"].str.split("/", expand=True)
    points["买报价_点"] = pd.to_numeric(sides[0], errors="coerce")
    points["卖报价_点"] = pd.to_numeric(sides[1], errors="coerce")
    points["采集日期"] = END
    points["来源"] = source
    points.to_csv(HISTORY / "人民币外汇远掉双边报价_快照.csv", index=False, encoding="utf-8-sig")

    usd = points.loc[points["货币对"].eq("USD/CNY")]
    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.plot(usd["期限"], usd["买报价_点"], marker="o", label="买报价")
    axis.plot(usd["期限"], usd["卖报价_点"], marker="x", linestyle="--", label="卖报价")
    axis.set(title=f"美元兑人民币远掉报价（{END}采集）", ylabel="报价点")
    axis.grid(axis="y", alpha=.22)
    axis.legend(frameon=False)
    figure.text(.10, .015, "来源：中国外汇交易中心。横轴为到期期限，两条报价线可重合。", fontsize=8)
    figure.tight_layout(rect=(0, .05, 1, 1))
    figure.savefig(PLOTS / "美元兑人民币远掉报价_快照.png", dpi=145)
    plt.close(figure)


def market_sources(folder):
    parts = [pd.read_csv(folder / "china_bond.csv")]
    parts.extend(pd.read_csv(path) for path in sorted(folder.glob("china_bond2022*.csv")))
    curves = pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "曲线名称"]).sort_values(["日期", "曲线名称"])
    curves["单位"] = "%"
    curves["来源"] = BOND
    curves.to_csv(HISTORY / "中债三类收益率曲线_日度.csv", index=False, encoding="utf-8-sig")
    names = {
        "中债国债收益率曲线": "国债",
        "中债中短期票据收益率曲线(AAA)": "AAA中短期票据",
        "中债商业银行普通债收益率曲线(AAA)": "AAA商业银行普通债",
    }
    panel = curves.pivot(index="日期", columns="曲线名称", values="3年").rename(columns=names).reset_index()
    for label in ["AAA中短期票据", "AAA商业银行普通债"]:
        panel[label + "利差"] = ((panel[label] - panel["国债"]) * 100).round(4)
    save("中债同期限AAA信用利差", panel, "日期", [("AAA中短期票据利差", "AAA中短期票据"), ("AAA商业银行普通债利差", "AAA商业银行普通债")],
         "基点。源收益率列为%", BOND, "中债三年期估值曲线差，同日同期限。原始收益率保留在 CSV。")

    shares = pd.read_csv(folder / "etf_shares.csv")
    shares["基金份额"] = shares["基金份额"].round().astype("Int64")
    shares["基金份额亿份"] = shares["基金份额"] / 100_000_000
    save("上证50ETF_510050历史份额", shares, "统计日期", [("基金份额亿份", "基金份额")],
         "亿份。原始份额另列", "https://www.sse.com.cn/assortment/fund/etf/list/scale/", "来源：上海证券交易所。年末交易日和2026年部分观察日，数据为份额存量。")

    index = pd.read_csv(HISTORY / "上证综指_新浪_AKShare.csv", usecols=["date", "close"]).sort_values("date")
    index["收盘价回撤"] = (index["close"] / index["close"].cummax() - 1) * 100
    index["20日年化实现波动率"] = index["close"].pct_change().rolling(20).std() * (252 ** .5) * 100
    save("上证综指收盘价回撤与实现波动率", index, "date", [("收盘价回撤", "自样本起始以来的回撤"), ("20日年化实现波动率", "20日年化实现波动率")],
         "%", "https://finance.sina.com.cn/realstock/company/sh000001/nc.shtml", "收盘价指数。实现波动率为20个交易日日收益样本标准差乘以√252。")

    mirror = [
        ("贵州茅台估值", "数据日期", [("PE(TTM)", "滚动市盈率")], "倍", "贵州茅台滚动市盈率"),
        ("贵州茅台估值", "数据日期", [("市净率", "市净率")], "倍", "贵州茅台市净率"),
        ("沪铜连续合约", "date", [("close", "收盘价")], "元/吨", "沪铜期货连续行情"),
        ("黄金连续合约", "date", [("close", "收盘价")], "元/克", "黄金期货连续行情"),
        ("原油连续合约", "date", [("close", "收盘价")], "元/桶", "原油期货连续行情"),
        ("人民币汇率中间价", "日期", [("美元/人民币_中间价", "美元兑人民币")], "人民币元/美元", "美元兑人民币中间价_历史镜像"),
    ]
    for name, date, fields, unit, title in mirror:
        data = pd.read_csv(HISTORY / f"{name}_AKShare.csv")
        plot(title, data, date, fields, unit, "来源：公开镜像，经AKShare获取。采集渠道和字段见市场与行业采集记录。")
    summary = pd.read_csv(HISTORY / "贵州茅台财务摘要_AKShare.csv")
    labels = ["毛利率", "净资产收益率(ROE)", "投入资本回报率", "资产负债率"]
    data = summary.loc[summary["指标"].isin(labels)].drop_duplicates("指标").set_index("指标")
    periods = [column for column in data.columns if column.isdigit() and column.endswith("1231")]
    annual = data[periods].transpose().reset_index(names="报告期")
    annual["报告期"] = pd.to_datetime(annual["报告期"], format="%Y%m%d")
    save("贵州茅台年度盈利与杠杆指标", annual, "报告期", [(label, label) for label in labels], "%",
         "https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialSummary/stockid/600519.phtml",
         "来源：新浪财经财务摘要经AKShare获取。供应商派生指标，具体计算口径见公司年度报告。")


def supplemental_sources(folder):
    mirror = "https://emweb.securities.eastmoney.com/PC_HSF10/NewFinanceAnalysis/Index?type=web&code=sh600519"
    metrics = {
        "maotai_profit": ["OPERATE_INCOME", "OPERATE_COST", "TOTAL_PROFIT", "INTEREST_EXPENSE", "PARENT_NETPROFIT"],
        "maotai_balance": ["TOTAL_ASSETS", "TOTAL_LIABILITIES", "TOTAL_PARENT_EQUITY", "MINORITY_EQUITY",
                           "MONETARYFUNDS", "SHORT_LOAN", "LONG_LOAN", "BOND_PAYABLE", "LEASE_LIAB", "NONCURRENT_LIAB_1YEAR"],
        "maotai_cash": ["NETCASH_OPERATE", "CONSTRUCT_LONG_ASSET", "FA_IR_DEPR", "IA_AMORTIZE", "LPE_AMORTIZE", "USERIGHT_ASSET_AMORTIZE", "END_CASH_EQUIVALENTS"],
    }
    tables = []
    for name, fields in metrics.items():
        raw = pd.read_csv(folder / f"{name}.csv", usecols=["REPORT_DATE", "NOTICE_DATE", "REPORT_TYPE", *fields])
        annual = raw.loc[raw.REPORT_TYPE.eq("年报")].drop(columns="REPORT_TYPE").rename(columns={"NOTICE_DATE": f"{name}_披露日"})
        tables.append(annual.set_index("REPORT_DATE", verify_integrity=True))
    company = pd.concat(tables, axis=1, join="inner").sort_index().reset_index()
    company["报告期"] = pd.to_datetime(company["REPORT_DATE"])
    company = company.loc[company["报告期"].between(START, END)].copy()
    company["毛利率_%"] = (1 - company.OPERATE_COST / company.OPERATE_INCOME) * 100
    company["资产负债率_%"] = company.TOTAL_LIABILITIES / company.TOTAL_ASSETS * 100
    company["经营现金流_亿元"] = company.NETCASH_OPERATE / 100_000_000
    company["现金资本支出_亿元"] = company.CONSTRUCT_LONG_ASSET / 100_000_000
    company["经营现金流减资本支出_亿元"] = company["经营现金流_亿元"] - company["现金资本支出_亿元"]
    company["来源"] = mirror
    company.to_csv(HISTORY / "贵州茅台年度三表与派生指标.csv", encoding="utf-8-sig", index=False)
    plot("贵州茅台年度经营与自由现金流", company, "报告期",
         [("经营现金流_亿元", "经营现金流"), ("经营现金流减资本支出_亿元", "经营现金流减现金资本支出")],
         "亿元", "来源：东方财富财报镜像。自由现金流使用简化定义，披露日见数据表。")
    plot("贵州茅台年度毛利率与资产负债率", company, "报告期",
         [("毛利率_%", "毛利率"), ("资产负债率_%", "资产负债率")],
         "%", "来源：东方财富财报镜像。报告期与公告日见数据表。")
    market = pd.read_csv(HISTORY / "贵州茅台估值_AKShare.csv", usecols=["数据日期", "总市值"])
    market["估值交易日"] = pd.to_datetime(market.pop("数据日期"))
    company["最晚公告日"] = company[[f"{name}_披露日" for name in metrics]].apply(pd.to_datetime).max(axis=1)
    valued = pd.merge_asof(company.sort_values("最晚公告日"), market.sort_values("估值交易日"),
                           left_on="最晚公告日", right_on="估值交易日", direction="forward", allow_exact_matches=False)
    debt_fields = ["SHORT_LOAN", "LONG_LOAN", "BOND_PAYABLE", "LEASE_LIAB", "NONCURRENT_LIAB_1YEAR"]
    depreciation_fields = ["FA_IR_DEPR", "IA_AMORTIZE", "LPE_AMORTIZE", "USERIGHT_ASSET_AMORTIZE"]
    valued["简化EV"] = (valued["总市值"] + valued[debt_fields].fillna(0).sum(axis=1)
                       + valued["MINORITY_EQUITY"] - valued["END_CASH_EQUIVALENTS"])
    valued["简化EBITDA"] = (valued["TOTAL_PROFIT"] + valued["INTEREST_EXPENSE"].fillna(0)
                           + valued[depreciation_fields].fillna(0).sum(axis=1))
    valued["简化EV_EBITDA"] = valued["简化EV"].div(valued["简化EBITDA"].where(valued["简化EBITDA"] > 0))
    keep = ["报告期", "最晚公告日", "估值交易日", "总市值", "MINORITY_EQUITY", "END_CASH_EQUIVALENTS",
            "TOTAL_PROFIT", "INTEREST_EXPENSE", *debt_fields, *depreciation_fields, "简化EV", "简化EBITDA", "简化EV_EBITDA"]
    save("贵州茅台简化EV_EBITDA", valued[keep], "估值交易日", [("简化EV_EBITDA", "简化EV/EBITDA")], "倍。金额字段为人民币元",
         mirror, "使用年度三表和公告下一交易日市值。负债项与折旧摊销的范围见指标字典。")

    oil = pd.read_excel(BytesIO((folder / "eia_crude.raw").read_bytes()), sheet_name="Data 1", skiprows=3,
                        header=None, names=["周末日期", "商业原油库存"])
    save("美国商业原油库存", oil.dropna(), "周末日期", [("商业原油库存", "库存")], "千桶",
         "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=WCESTUS1", "来源：美国能源信息署，周末库存，排除战略石油储备。")

    raw_table = next(table for table in pd.read_html(BytesIO((folder / "etf_flow.raw").read_bytes()), encoding="gb18030")
                     if table.shape[1] == 7 and table.iloc[:, 3].astype(str).str.contains("总申购").any())
    flow = raw_table.copy()
    flow.columns = ["报告期", "期初份额", "期末份额", "总申购", "总赎回", "净申赎", "净申赎比例"]
    flow["报告期"] = pd.to_datetime(flow["报告期"], format="%Y/%m/%d", errors="coerce")
    for field in ["期初份额", "期末份额", "总申购", "总赎回", "净申赎"]:
        flow[field] = pd.to_numeric(flow[field].astype(str).str.replace(",", "", regex=False), errors="coerce")
    flow = flow.dropna(subset=["报告期", "期初份额", "期末份额", "净申赎"]).sort_values("报告期")
    quarters = []
    for date, candidates in flow.groupby("报告期"):
        prev = flow.loc[flow["报告期"].eq(date - pd.offsets.QuarterEnd())]["期末份额"]
        consistent = candidates.loc[(candidates["总申购"] - candidates["总赎回"] - candidates["净申赎"]).abs() < 100_000]
        if not prev.empty:
            consistent = consistent.loc[(consistent["期初份额"] - prev.iloc[0]).abs() < 100_000]
        if len(consistent) == 1:
            quarters.append(consistent)
    quarterly_flow = pd.concat(quarters).copy()
    quarterly_flow["净申赎_亿份"] = quarterly_flow["净申赎"] / 100_000_000
    save("上证50ETF季度净申购份额", quarterly_flow, "报告期", [("净申赎_亿份", "季度净申购")],
         "亿份。原始列单位为份", "https://stock.finance.sina.com.cn/fundInfo/view/FundInfo_SGSH.php?symbol=510050",
         "来源：新浪财报镜像。以紧邻上季期末核对单季口径，排除同日的半年或全年累计值。")

    fx = pd.read_csv(folder / "fx_usd.csv").dropna(subset=["央行中间价"])
    fx["中间价"] = fx["央行中间价"] / 100
    save("美元兑人民币中间价_2021起", fx[["日期", "中间价", "央行中间价"]], "日期", [("中间价", "中间价")],
         "人民币元/美元", "https://biz.finance.sina.com.cn/forex/forex.php", "来源：新浪财经镜像的央行中间价列。原值以每100美元报价，折算为每美元。")

    industry = pd.read_csv(folder / "industry_index.csv")
    save("中证主要消费指数行情_000932", industry, "date", [("close", "收盘点位")], "指数点",
         "https://www.csindex.com.cn/#/indices/family/detail?indexCode=000932", "来源：新浪行情镜像，指数代码000932。")

    issuance = pd.read_csv(folder / "bond_issuance.csv", dtype={"债券代码": str})
    issuance["来源"] = "https://webapi.cninfo.com.cn/#/thematicStatistics"
    issuance = issuance.loc[issuance["发行起始日"].between("2026-01-01", END)]
    issuance.to_csv(HISTORY / "地方政府债券发行明细_2026_巨潮.csv", index=False, encoding="utf-8-sig")
    monthly = issuance.drop_duplicates(["债券代码", "发行起始日"]).groupby(issuance["发行起始日"].str[:7])["债券代码"].count().rename("发行条数").reset_index()
    monthly["月份"] = monthly["发行起始日"] + "-01"
    plot("地方政府债券发行明细条数_2026", monthly, "月份", [("发行条数", "数据条数")], "条",
         "来源：巨潮资讯公开发行明细，按债券代码和起始日去重。末月仅截至采集日。")

    futures = pd.read_csv(folder / "if_future.csv").loc[:, ["date", "close"]].rename(columns={"close": "股指期货连续收盘价"})
    spot = pd.read_csv(folder / "hs300.csv").loc[:, ["date", "close"]].rename(columns={"close": "沪深300指数收盘点位"})
    basis = spot.merge(futures, on="date", how="inner", validate="one_to_one").dropna()
    basis["现货减期货"] = basis["沪深300指数收盘点位"] - basis["股指期货连续收盘价"]
    save("沪深300股指期货收盘基差", basis, "date", [("现货减期货", "现货减期货")], "指数点",
         "https://finance.sina.com.cn/futures/quotes/IF0.shtml", "来源：新浪连续期货及沪深300指数日线。同交易日收盘配对，换月可产生跳点。")

    sample_codes = ["sh600519", "sh600000", "sh601398", "sh600036", "sh601318", "sh601857", "sh600900", "sh601888", "sz000333", "sz000651"]
    prices = []
    for code in sample_codes:
        history = pd.read_csv(folder / f"{code}.csv").set_index("date")["close"].sort_index()
        prices.append(history.rename(code))
    panel = pd.concat(prices, axis=1).sort_index().pct_change(fill_method=None)
    panel["有收益率样本数"] = panel.notna().sum(axis=1)
    panel["上涨样本占比"] = panel[sample_codes].gt(0).sum(axis=1) / panel["有收益率样本数"] * 100
    save("A股10只固定样本历史市场宽度", panel.dropna(subset=["上涨样本占比"]).reset_index(), "date",
         [("上涨样本占比", "上涨样本占比")], "%。代码列为单股日收益率小数",
         "https://finance.sina.com.cn/stock/", "新浪前复权收盘价。仅表示所列固定股票中、当日有收益率记录的样本。")

    stock = pd.read_csv(folder / "market_width.csv").set_index("item")["value"]
    stamp = stock["统计日期"]
    names = ["上涨", "下跌", "平盘", "停牌"]
    values = [int(float(stock[name])) for name in names]
    width = pd.DataFrame({"统计时间": stamp, "状态": names, "数量": values, "来源": "https://legulegu.com/stockdata/market-activity"})
    width.to_csv(HISTORY / "A股市场宽度_盘中样本.csv", index=False, encoding="utf-8-sig")
    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.bar(names, values, color=["#d66345", "#287457", "#929aa4", "#73737b"])
    axis.set(title=f"A股市场宽度，{stamp}", ylabel="证券数量")
    axis.grid(axis="y", alpha=.2)
    figure.text(.1, .01, "来源：乐咕乐股，经AKShare取得。盘中统计。", fontsize=8)
    figure.tight_layout(rect=(0, .04, 1, 1))
    figure.savefig(PLOTS / "A股市场宽度_盘中样本.png", dpi=145)
    plt.close(figure)

    for name, key, fields, unit, note in [
        ("中国GDP初值与核实值", "年度", [("修订金额_亿元", "修订金额")], "亿元", "来源：国家统计局历年公告。2023年含经济普查和核算方法调整。"),
        ("国有土地使用权出让收入_年度", "年度", [("收入_亿元", "国有土地使用权出让收入")], "亿元", "来源：财政部各年财政收支发布，执行快报口径。"),
        ("中国地方政府债券到期偿还本金_年度", "年度", [("到期偿还本金_亿元", "到期偿还本金")], "亿元", "来源：财政部各年12月地方债公告。"),
        ("中国保险业原保费与赔付_年度", "年度", [("原保险保费收入_万亿元", "原保费"), ("赔付_万亿元", "赔付与给付")], "万亿元", "监管统计及其转述，数字按披露精度保存。逐年来源见CSV。"),
        ("商业银行净息差_年度", "年度", [("净息差_百分比", "净息差")], "%", "监管数据及其转述。2023年通过披露变动量反算，来源见CSV。"),
        ("人保财险综合赔付率与成本率", "年度", [("综合赔付率_百分比", "综合赔付率"), ("综合成本率_百分比", "综合成本率")], "%", "来源：中国人保年报及其摘要。适用人保财险。"),
        ("中国住户存款与新增贷款_年度", "年度", [("人民币住户贷款新增_万亿元", "全年人民币住户新增贷款")], "万亿元", "来源：人民银行统计或其转述。CSV同时收录统计公报中的本外币住户存款期末余额。"),
    ]:
        data = pd.read_csv(HISTORY / f"{name}.csv")
        data[key] = data[key].astype(str) + "-12-31"
        plot(name, data, key, fields, unit, note)

    inventory = pd.read_csv(HISTORY / "中国全国商品房待售面积_年末与最新.csv")
    plot("中国全国商品房待售面积", inventory, "观察日期", [("面积_万平方米", "商品房待售面积")], "万平方米", "来源：国家统计局。2021—2025年为年末，2026年为11月末。")
    insurance = pd.read_csv(HISTORY / "中国保险业偿付能力_披露期点.csv").set_index("统计期")
    insurance = insurance.reindex(pd.date_range("2021-03-31", "2026-09-30", freq="QE-DEC").strftime("%Y-%m-%d")).rename_axis("统计期").reset_index()
    plot("中国保险业偿付能力_披露期点", insurance, "统计期", [("综合偿付能力_百分比", "综合偿付能力"), ("核心偿付能力_百分比", "核心偿付能力")], "%", "来源：监管公告及其转述。按报告中的实际观察季度记录，缺期留空。")
    social = pd.read_csv(HISTORY / "中国社融存量_已核对观察期.csv").set_index("统计月")
    social = social.reindex(pd.date_range(START, "2026-11-01", freq="MS").strftime("%Y-%m-%d")).rename_axis("统计月").reset_index()
    plot("中国社融存量同比_已核对观察期", social, "统计月", [("同比增速_百分比", "存量同比")], "%", "来源：人民银行、国家统计局及转述；同比采用逐月公布或修订表的增速。")
    plot("中国社融存量余额", social, "统计月", [("社融存量_万亿元", "社融存量")], "万亿元", "来源：人民银行、国家统计局及转述。统计口径调整和数据版本见索引。")

    local_bonds = pd.read_csv(HISTORY / "中国地方政府债券发行与偿还_累计.csv")
    figure, axis = plt.subplots(figsize=(9.4, 4.7))
    local_bonds.set_index("统计期")[["发行额_亿元", "到期偿还本金_亿元"]].rename(
        columns={"发行额_亿元": "发行额", "到期偿还本金_亿元": "到期偿还本金"}
    ).plot.bar(ax=axis, rot=0, color=["#3078a3", "#bb6749"])
    axis.set(title="地方政府债券发行与到期偿还本金", xlabel=None, ylabel="亿元")
    axis.grid(axis="y", alpha=.22)
    figure.text(.10, .015, "来源：财政部。2026年为1至10月累计，其余为全年。", fontsize=8)
    figure.tight_layout(rect=(0, .05, 1, 1))
    figure.savefig(PLOTS / "中国地方政府债券发行与偿还_累计.png", dpi=145)
    plt.close(figure)

    repo = pd.read_csv(HISTORY / "中国7天期逆回购操作利率调整.csv")
    lpr = pd.read_csv(HISTORY / "中国_LPR_AKShare.csv")
    lpr = lpr.loc[lpr["TRADE_DATE"].between(START, END) & lpr["LPR1Y"].notna()].sort_values("TRADE_DATE")
    figure, axis = plt.subplots(figsize=(9.4, 4.7))
    axis.step(pd.to_datetime(lpr["TRADE_DATE"]), lpr["LPR1Y"], where="post", label="1年LPR")
    axis.step(pd.to_datetime(lpr["TRADE_DATE"]), lpr["LPR5Y"], where="post", label="5年以上LPR")
    dates = pd.to_datetime(repo["日期"])
    axis.step(dates, repo["操作利率_百分比"], where="post", label="7天逆回购固定操作利率")
    axis.axvline(dates.iloc[-1], linestyle="--", color="#666", linewidth=.8)
    axis.set(title="中国LPR与7天期逆回购操作利率", ylabel="%")
    axis.grid(axis="y", alpha=.2)
    axis.legend(frameon=False)
    figure.text(.1, .01, "LPR为公开镜像。虚线为2026年11月7天期逆回购招标方式变化。", fontsize=8)
    figure.tight_layout(rect=(0, .04, 1, 1))
    figure.savefig(PLOTS / "中国LPR与7天期逆回购利率.png", dpi=145)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_dir", type=Path)
    sources = parser.parse_args().source_dir
    nbs_charts()
    market_sources(sources)
    fx_quote_snapshot(sources)
    public_sources(sources)
    supplemental_sources(sources)
