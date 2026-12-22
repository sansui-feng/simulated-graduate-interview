"""Prepare supplementary domestic market, labour and housing series."""
import argparse
import json
from pathlib import Path

import pandas as pd

from 整理补采数据 import HISTORY, PLOTS, plt, plot

START, END = "2021-01-01", "2026-12-17"


def export(name, data):
    data.to_csv(HISTORY / f"{name}.csv", index=False, encoding="utf-8-sig")


def funding(folder):
    repo = pd.read_csv(folder / "repo_fixings.csv").rename(columns={"date": "日期"})
    repo = repo.loc[repo["日期"].between(START, END)].sort_values("日期")
    assert repo["日期"].is_unique, "回购定盘利率日期重复"
    repo["单位"] = "%（年化）"
    repo["来源"] = "https://www.chinamoney.com.cn/chinese/bkfrr/"
    export("中国银行间回购定盘利率_FR与FDR", repo)

    shibor = []
    for file, tenor in (("on", "隔夜Shibor"), ("1w", "1周Shibor"), ("3m", "3月Shibor")):
        data = pd.read_csv(folder / f"shibor_{file}_em.csv")
        shibor.append(data.set_index("报告日")["利率"].rename(tenor))
    panel = pd.concat(shibor, axis=1).sort_index().loc[START:END].rename_axis("日期").reset_index()
    assert panel["日期"].is_unique, "Shibor日期重复"
    panel["单位"] = "%（年化）"
    panel["来源"] = "https://data.eastmoney.com/shibor/shibor.aspx"
    export("中国Shibor隔夜一周三月_日度", panel)
    comparison = repo[["日期", "FR007", "FDR007"]].merge(panel[["日期", "1周Shibor"]], on="日期", how="outer")
    plot("中国7天回购定盘与一周Shibor", comparison, "日期", [(name, name) for name in ("FR007", "FDR007", "1周Shibor")],
         "%（年化）", "中国货币网回购定盘、东方财富Shibor镜像。FDR007为上午样本定盘利率。")
    mlf = pd.read_csv(HISTORY / "中国一年期MLF中标利率变更.csv")
    mlf["日期"] = pd.to_datetime(mlf["日期"])
    stop = mlf.loc[mlf["中标利率_年化百分比"].isna(), "日期"].iloc[0]
    values = mlf["中标利率_年化百分比"].ffill()
    fig, axis = plt.subplots(figsize=(9.4, 4.7))
    axis.step(mlf["日期"], values, where="post", color="#195c78")
    axis.axvline(stop, linewidth=.8, linestyle="--", color="#777")
    axis.set(title="一年期MLF统一中标利率的历史变更", ylabel="%（年化）")
    axis.grid(axis="y", alpha=.2)
    fig.text(.1, .015, "人民银行公告及引用。虚线标记公布取消统一中标利率的日期。", fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.savefig(PLOTS / "中国一年期MLF历史统一中标利率.png", dpi=145)
    plt.close(fig)


def unemployment(folder):
    src = "https://data.stats.gov.cn/dg/website/page.html"
    raw = json.loads((folder / "nbs_unemployment.raw").read_bytes())["data"]
    rows = []
    for period in raw:
        month = f"{period['code'][:4]}-{period['code'][4:6]}"
        for field in period["values"]:
            if field["value"] in ("", None):
                continue
            name = field["i_showname"].split("(")[0].strip()
            method = "自2023年12月起公布的不含在校生口径" if "岁" in name and month >= "2023-12" else ""
            if "岁" in name and not method:
                method = "旧口径"
            rows.append({"统计月": month, "指标": name, "值": float(field["value"]), "单位": field["du_name"],
                         "口径": method, "指标编码": field["_id"], "来源": src})
    frame = pd.DataFrame(rows).sort_values(["统计月", "指标"])
    current = {"全国城镇调查失业率": 5.1, "31个大城市城镇调查失业率": 5.0, "企业就业人员周平均工作时间": 48.3}
    for name, value in current.items():
        previous = frame.loc[frame["指标"].eq(name)]
        if not previous["统计月"].eq("2026-11").any():
            row = previous.iloc[-1].to_dict()
            row.update({"统计月": "2026-11", "值": value, "来源": "https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966084.html"})
            frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    if frame.duplicated(["统计月", "指标"]).any():
        raise ValueError("失业率分项存在重复观察")
    export("中国城镇调查失业率分项_国家统计局", frame.sort_values(["统计月", "指标"]))
    recent = frame.loc[frame["口径"].eq("自2023年12月起公布的不含在校生口径")]
    panel = recent.pivot(index="统计月", columns="指标", values="值").reset_index()
    fields = [(name, name.split("劳动力")[0].removeprefix("全国城镇"))
              for name in panel.columns if name != "统计月"]
    plot("城镇分年龄调查失业率_不含在校生", panel, "统计月", fields, "%",
         "国家统计局。2023年12月起的分年龄口径，不含在校生。")


def housing(folder):
    data = pd.read_csv(folder / "housing70.csv").rename(columns={
        "REPORT_DATE": "统计月", "CITY": "城市",
        "FIRST_COMHOUSE_SAME": "新建住宅同比指数", "FIRST_COMHOUSE_SEQUENTIAL": "新建住宅环比指数",
        "FIRST_COMHOUSE_BASE": "新建住宅定基指数", "SECOND_HOUSE_SAME": "二手住宅同比指数",
        "SECOND_HOUSE_SEQUENTIAL": "二手住宅环比指数", "SECOND_HOUSE_BASE": "二手住宅定基指数",
        "REPORT_DAY": "镜像标注发布日期",
    })
    data["统计月"] = data["统计月"].str[:7]
    data["镜像标注发布日期"] = data["镜像标注发布日期"].str[:10]
    if data.duplicated(["统计月", "城市"]).any() or not data.groupby("统计月")["城市"].nunique().eq(70).all():
        raise ValueError("70城数据存在重复或缺城")
    data["来源"] = "https://data.eastmoney.com/cjsj/newhouse.html"
    export("中国70城新房与二手住宅价格指数", data.sort_values(["统计月", "城市"]))
    counts = data.assign(新房上涨=data["新建住宅环比指数"].gt(100), 二手房上涨=data["二手住宅环比指数"].gt(100))
    counts = counts.groupby("统计月", as_index=False)[["新房上涨", "二手房上涨"]].sum()
    plot("70城住宅价格环比上涨城市数", counts, "统计月", [("新房上涨", "新房"), ("二手房上涨", "二手房")],
         "城市数", "东方财富镜像。按公开环比指数大于100逐城计数。")


def market_samples(folder):
    profiles = {
        "sh000905": "中证500", "sh000852": "中证1000", "sh000688": "科创50", "sz399006": "创业板指",
        "sh000931": "中证可选消费", "sh000933": "中证医药卫生", "sh000934": "中证金融",
        "sh510300": "沪深300ETF", "sz159915": "创业板ETF", "sh588000": "科创50ETF",
    }
    new = []
    for code, name in profiles.items():
        path = folder / f"{code}.csv"
        if not path.exists():
            continue
        frame = pd.read_csv(path).loc[:, ["date", "open", "high", "low", "close", "volume"]].copy()
        frame = frame.loc[frame["date"].between(START, END)]
        frame["代码"], frame["名称"] = code[2:], name
        frame["类型"] = "ETF二级市场价格" if name.endswith("ETF") else "指数点位"
        frame["来源"] = f"https://finance.sina.com.cn/realstock/company/{code}/nc.shtml"
        new.append(frame)
    sample = pd.concat(new, ignore_index=True).sort_values(["代码", "date"])
    assert not sample.duplicated(["代码", "date"]).any(), "新增行情样本有重复交易日"
    export("中国宽基行业指数与ETF二级市场行情_补充样本", sample)
    for kind, title in (("指数点位", "中国宽基与行业指数收盘对比"), ("ETF二级市场价格", "宽基ETF二级市场收盘对比")):
        levels = sample.loc[sample["类型"].eq(kind)].pivot(index="date", columns="名称", values="close").dropna()
        rebased = (levels / levels.iloc[0] * 100).reset_index()
        plot(title, rebased, "date", [(name, name) for name in levels.columns], "共同首日＝100",
             "新浪财经日行情。对比收盘价格或指数的变化，未计入现金分红。")
    nav = []
    labels = {"FSRQ": "净值日", "DWJZ": "单位净值", "LJJZ": "累计净值", "JZZZL": "日净值增长率%",
              "SGZT": "申购状态", "SHZT": "赎回状态"}
    for code in ("510300", "159915", "588000"):
        path = folder / f"nav_complete_{code}.csv"
        if not path.exists():
            continue
        data = pd.read_csv(path).rename(columns=labels)
        data["基金代码"], data["名称"] = code, profiles[("sz" if code == "159915" else "sh") + code]
        data["来源"] = f"https://fundf10.eastmoney.com/jjjz_{code}.html"
        nav.append(data)
    if nav:
        nav = pd.concat(nav, ignore_index=True).sort_values(["基金代码", "净值日"])
        assert not nav.duplicated(["基金代码", "净值日"]).any(), "ETF净值存在重复日期"
        export("宽基ETF单位与累计净值_补充样本", nav)
        net = nav.pivot(index="净值日", columns="名称", values="单位净值").dropna()
        plot("宽基ETF单位净值对比", (net / net.iloc[0] * 100).reset_index(), "净值日",
             [(name, name) for name in net.columns], "共同首日＝100", "天天基金公布的单位净值。累计净值及申购赎回状态见CSV。")


def companies(folder):
    labels = {
        "SECUCODE": "证券代码", "SECURITY_NAME_ABBR": "公司", "REPORT_DATE": "报告期",
        "NOTICE_DATE": "公告日", "CURRENCY": "币种", "TOTALOPERATEREVE": "营业总收入",
        "PARENTNETPROFIT": "归母净利润", "EPSJB": "基本每股收益", "ROEJQ": "加权净资产收益率%",
        "ZCFZL": "资产负债率%", "MGJYXJJE": "每股经营现金流", "ROIC": "投入资本回报率%",
        "NET_INTEREST_MARGIN": "净息差%", "NEWCAPITALADER": "资本充足率%",
        "NONPERLOAN": "不良贷款率%", "BLDKBBL": "拨备覆盖率%",
    }
    samples = []
    for code in ("600036.SH", "600900.SH", "000333.SZ", "601318.SH"):
        raw = pd.read_csv(folder / f"{code}.csv")
        frame = raw[list(labels)].rename(columns=labels)
        frame["报告期"] = frame["报告期"].str[:10]
        frame["公告日"] = frame["公告日"].str[:10]
        frame = frame.loc[frame["报告期"].between(START, END) & frame["公告日"].le(END)].copy()
        frame["来源"] = f"https://emweb.securities.eastmoney.com/PC_HSF10/NewFinanceAnalysis/Index?type=web&code={code[-2:].lower()}{code[:6]}"
        samples.append(frame)
    companies = pd.concat(samples, ignore_index=True).sort_values(["证券代码", "报告期"])
    assert not companies.duplicated(["证券代码", "报告期"]).any(), "公司财务样本存在重复报告期"
    export("上市公司财务指标_四家公司披露镜像", companies)
    annual = companies.loc[companies["报告期"].str.endswith("-12-31")]
    value = "加权净资产收益率%"
    panel = annual.pivot(index="报告期", columns="公司", values=value).reset_index()
    plot("四家上市公司年度加权ROE", panel, "报告期", [(name, name) for name in panel.columns if name != "报告期"], "%",
         "东方财富财务披露镜像。各行业的杠杆及会计口径应结合原报表使用。")


def derivatives(folder):
    steel = pd.read_csv(folder / "rb_spot.csv")
    steel = steel.loc[steel["日期"].between(START, END)].sort_values("日期")
    if steel["日期"].duplicated().any():
        raise ValueError("螺纹钢报价有重复日期")
    steel["现货减期货_元每吨"] = steel["现货价格"] - steel["期货收盘价"]
    steel["来源"] = "https://www.99qh.com/data/spotTrend"
    export("螺纹钢现货与期货收盘基差_99期货样本", steel)
    plot("螺纹钢现货减期货收盘价", steel, "日期", [("现货减期货_元每吨", "现货减期货")], "元/吨",
         "99期货同表报价。原表未逐期列示现货交割品级与具体期货合约。", 0)

    labels = {
        "TRADE_DATE": "日期", "SECURITY_ID": "合约交易代码", "CONTRACT_ID": "合约编码",
        "CONTRACT_SYMBOL": "合约简称", "CONTRACT_TYPE": "认购认沽", "IMPLC_VOLATLTY": "隐含波动率原值",
        "DELTA_VALUE": "Delta", "THETA_VALUE": "Theta", "GAMMA_VALUE": "Gamma",
        "VEGA_VALUE": "Vega", "RHO_VALUE": "Rho",
    }
    frames = [pd.read_csv(path).rename(columns=labels)[list(labels.values())]
              for path in sorted((folder / "options").glob("*.csv"))]
    risk = pd.concat(frames, ignore_index=True).sort_values(["日期", "合约编码"])
    if risk.duplicated(["日期", "合约编码"]).any():
        raise ValueError("上交所期权有重复合约及交易日")
    risk["到期月份"] = risk["合约编码"].str[7:11].str.replace(r"(\d{2})(\d{2})", r"20\1-\2", regex=True)
    risk["隐含波动率_%"] = risk["隐含波动率原值"].where(risk["隐含波动率原值"].gt(0)) * 100
    risk["来源"] = "https://www.sse.com.cn/assortment/options/risk/"
    export("上证50ETF期权风险指标_月末逐合约", risk)
    atm = risk.loc[risk["Delta"].abs().between(.35, .65) & risk["隐含波动率_%"].notna()].copy()
    front = atm.groupby(["日期", "认购认沽"])["到期月份"].transform("min")
    atm = atm.loc[atm["到期月份"].eq(front)]
    panel = atm.pivot_table(index="日期", columns="认购认沽", values="隐含波动率_%", aggfunc="median").reset_index()
    plot("上证50ETF期权近月近似平值隐含波动率", panel, "日期",
         [("认购", "认购"), ("认沽", "认沽")], "%",
         "上交所月末截面。绝对Delta为0.35–0.65的最近可用到期合约隐含波动率中位数。")


def local_bonds(folder):
    source = "https://bond.sse.com.cn/disclosure/info/ltb/"
    raw = pd.read_excel(folder / "sse_local_bonds_download.raw", dtype={"债券代码": str})
    window = raw.loc[raw["上市日期"].le(END) & raw["到期日"].gt(END)].copy()
    window = window.rename(columns={"发行量|亿元": "原始发行量_亿元"})
    window["原始发行量_亿元"] = pd.to_numeric(window["原始发行量_亿元"], errors="coerce")
    if window["债券代码"].duplicated().any() or window["原始发行量_亿元"].isna().any():
        raise ValueError("上交所地方债代码重复或发行量缺失")
    window["公开到期年份"] = window["到期日"].str[:4]
    window["观察截止日"], window["来源"] = END, source
    export("上交所上市地方政府债券_逐券未来到期日", window.sort_values(["到期日", "债券代码"]))
    profile = window.groupby("公开到期年份", as_index=False).agg(
        债券只数=("债券代码", "size"), 原始发行量合计_亿元=("原始发行量_亿元", "sum")
    )
    profile["观察截止日"], profile["来源"] = END, source
    export("上交所上市地方债未来到期分布_原始发行量", profile)
    fig, axis = plt.subplots(figsize=(10.5, 4.7))
    axis.bar(profile["公开到期年份"].astype(int), profile["原始发行量合计_亿元"], color="#3078a3")
    axis.set(title="上交所上市地方债未来到期分布", ylabel="原始发行量（亿元）")
    axis.grid(axis="y", alpha=.2)
    fig.text(.1, .015, f"上交所，截至{END}。按公开到期年累计原始发行量，2026年仅含截点后的债券。", fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.savefig(PLOTS / "上交所上市地方债未来到期分布.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    folder = parser.parse_args().source_dir
    funding(folder)
    unemployment(folder)
    housing(folder)
    market_samples(folder)
    companies(folder)
    derivatives(folder)
    local_bonds(folder)
