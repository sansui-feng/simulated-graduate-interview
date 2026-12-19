"""用已下载的公开资料补录社融公告时点、回购利率和市场窗口。"""

import argparse
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup
import pandas as pd

from 整理补采数据 import HISTORY, plot
from 整理国内宏观发布事件 import market_windows, release_charts
from 整理社融与资金面 import CFETS, CFETS_CHART, save


AS_OF = pd.Timestamp("2026-12-18")
FIXINGS = "https://www.chinamoney.com.cn/chinese/bkfrr/"
BOND_QUERY = "https://yield.chinabond.com.cn/cbweb-pbc-web/pbc/query"
BOND_CURRENT = "https://yield.chinabond.com.cn/cbweb-pbc-web/pbc/more?locale=cn_zh"
STOCK_SOURCE = "https://finance.sina.com.cn/realstock/company/sh000300/nc.shtml"
OMO_NOTICE = "https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125431/125475/2026121808511469362/index.html"
DEC18_REPORT = "https://www.cnfin.com/hb-lb/detail/20261218/4511256_1.html"
AFRE_OCT_REPORT = "https://finance.caixin.com/m/2025-11-13/102382490.html"
AFRE_NOV_TABLE = "https://www.pbc.gov.cn/diaochatongjisi/attachDir/2026/12/2026121418364091718.xlsx"
AFRE_NOV_REPORT = "https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/lastest/rptid/850618240555/index.phtml"
JUL24_REPO_REPORT = "https://finance.sina.com.cn/money/fund/jjgsgd/2026-07-27/doc-inikfxaz3090836.shtml"


def load(name):
    return pd.read_csv(HISTORY / f"{name}.csv")


def add_rows(name, frame, keys):
    result = pd.concat([load(name), frame], ignore_index=True).drop_duplicates(keys, keep="last").sort_values(keys)
    save(name, result)
    return result


def html(path):
    return BeautifulSoup(path.read_bytes(), "html.parser", from_encoding="utf-8")


def revise_event_table():
    event = load("中国CPI_PMI_社融发布事件")
    release = load("中国社融_央行原始公告")
    afre = event["指标代码"].eq("afre")
    releases = release.loc[
        release["公告标题"].str.contains("增量统计|金融统计")
        & release["网页显示时间_北京时间"].notna()
    ].sort_values(["网页显示时间_北京时间", "来源"]).drop_duplicates("统计月").set_index("统计月")
    official = event.loc[afre, "统计月"].map(releases["网页显示时间_北京时间"])
    if official.isna().any() or not official.str[:10].equals(event.loc[afre, "发布日期_北京时间"]):
        raise ValueError("有社融公告缺少时间或公告日期与事件表冲突")
    event.loc[afre, "官方网页时间_北京时间"] = official
    event["官方网页时间来源"] = ""
    event.loc[~afre, "官方网页时间来源"] = event.loc[~afre, "事件来源"]
    event.loc[afre, "官方网页时间来源"] = event.loc[afre, "统计月"].map(releases["来源"])
    compare = event.loc[afre, [
        "统计月", "发布日期_北京时间", "官方网页时间_北京时间", "日历时间_北京时间",
        "发布时间依据", "市场匹配时点_北京时间", "官方网页时间来源", "日历来源",
    ]].copy()
    compare["网页显示减日历_分钟"] = (
        (pd.to_datetime(compare["官方网页时间_北京时间"]) - pd.to_datetime(compare["日历时间_北京时间"]))
        .dt.total_seconds().div(60).round(2)
    )
    save("中国社融_公告网页时间与日历核对", compare)

    october = afre & event["统计月"].eq("2025-10")
    event.loc[october, ["初值", "初值依据", "初值来源"]] = [
        8150, "发布日财经报道当月值", AFRE_OCT_REPORT,
    ]
    event.loc[october, "后续值减初值"] = event.loc[october, "后续可比值"] - 8150
    event.loc[october, "初值减预期"] = 8150 - event.loc[october, "事前预期"]
    november = afre & event["统计月"].eq("2026-11")
    official_november = load("中国社融_央行现有月表").set_index("统计月").loc["2026-11"]
    if official_november["增量来源"] != AFRE_NOV_TABLE:
        raise ValueError("2026年11月央行统计表已变化，请核对同日版本")
    november_value = int(official_november["增量_亿元"])
    event.loc[november, ["初值", "初值依据", "初值来源"]] = [
        november_value, "发布日央行月表可核单月值", AFRE_NOV_TABLE,
    ]
    event.loc[november, "后续值减初值"] = event.loc[november, "后续可比值"] - november_value
    event.loc[november, "初值减预期"] = november_value - event.loc[november, "事前预期"]
    event.loc[november, "修订状态"] = "同日央行月表与研究转引有差异，未核实修订"
    save("中国CPI_PMI_社融发布事件", event)
    versions = pd.DataFrame([
        {"统计月": "2025-10", "增量_亿元": 8150, "来源": AFRE_OCT_REPORT, "版本": "发布日财经报道当月值"},
        {"统计月": "2026-11", "增量_亿元": 16011, "来源": AFRE_NOV_REPORT,
         "版本": "发布日研究报告转引"},
        {"统计月": "2026-11", "增量_亿元": november_value, "来源": AFRE_NOV_TABLE, "版本": "同日央行月表"},
    ])
    add_rows("中国社融增量_历史版本", versions, ["统计月", "版本", "来源"])
    return event


def add_fixings(folder):
    frames = []
    for prefix, filename in (("FR", "frr-chrt.csv"), ("FDR", "fdr-chrt.csv")):
        frame = pd.read_csv(folder / filename, header=None, usecols=[0, 6, 7, 8])
        frame.columns = ["日期", *(prefix + term for term in ("001", "007", "014"))]
        frames.append(frame.loc[frame["日期"].isin(["2026-12-17", "2026-12-18"])])
    full = frames[0].merge(frames[1], on="日期", validate="one_to_one")
    if len(full) != 2 or full.isna().any().any():
        raise ValueError("中国货币网新增定盘数据未在两份序列中对齐")
    full["单位"], full["来源"] = "%（年化）", FIXINGS
    original = load("中国银行间回购定盘利率_FR与FDR")
    data = add_rows("中国银行间回购定盘利率_FR与FDR", full[original.columns], ["日期"])
    return data.set_index("日期")["FDR007"]


def rates(folder):
    report_urls = json.loads((folder / "dr-news-links.json").read_text(encoding="utf-8"))
    samples = []
    codes = ("DR001", "DR007", "DR014")
    for day, url in report_urls.items():
        page = html(folder / f"cnfin-{day}.raw")
        paragraphs = [re.sub(r"\s+", "", item.get_text()) for item in page.find_all("p")]
        text = "；".join(item for item in paragraphs if re.search(r"DR007[、加]", item) and "加权" in item)
        if day == "20260717":
            text = text.replace("DR0011加权", "DR001加权")  # 转载的代码后多出一个 1。
        row = {"日期": pd.Timestamp(day).date().isoformat(), "全日行情来源": url, "全日来源类型": "新华社新华财经日报转引"}
        for code in codes:
            match = re.search(rf"{code}(?:、R0\d{{2}})?加权平均利率[^；。%]*?(?:报|至)(\d+\.\d+)%?", text)
            if not match:
                raise ValueError(f"{day} 的报道无法定位 {code} 全日加权值")
            row[code] = float(match[1])
        samples.append(row)
    # 九泰基金周报明确标明周五收盘的隔夜和 7 天加权值。
    samples.append({"日期": "2026-07-24", "DR001": 1.3826, "DR007": 1.4023, "DR014": None,
                    "全日行情来源": JUL24_REPO_REPORT, "全日来源类型": "九泰基金债市周报转引"})
    reported = pd.DataFrame(samples)
    live = pd.read_csv(folder / "dr.raw", header=None, usecols=[0, 6, 7, 8])
    live.columns = ["日期", *codes]
    live = live.dropna(subset=["DR007"]).loc[lambda f: f["日期"].le(AS_OF.date().isoformat())].copy()
    overlap = live.merge(reported, on="日期", validate="one_to_one")
    if overlap.empty or any(not overlap[f"{code}_x"].eq(overlap[f"{code}_y"]).all() for code in codes):
        raise ValueError("中国货币网与新华财经同日数据不一致")
    live["全日行情来源"], live["全日数据接口"], live["全日来源类型"] = CFETS, CFETS_CHART, "中国货币网滚动行情"
    history = load("中国银行间质押式回购_全日DR007")
    if "全日来源类型" not in history:
        history["全日来源类型"] = "中国货币网滚动行情"
    rates = pd.concat([reported, history, live], ignore_index=True).drop_duplicates("日期", keep="last").sort_values("日期")
    fixings = add_fixings(folder)
    rates["FDR007"] = rates["日期"].map(fixings)
    rates["定盘来源"] = FIXINGS
    rates.loc[rates["FDR007"].isna(), "定盘来源"] = None
    rates["DR007减FDR007_bp"] = ((rates["DR007"] - rates["FDR007"]) * 100).round(2)
    rates = rates[["日期", *codes, "FDR007", "DR007减FDR007_bp", "全日行情来源",
                   "全日数据接口", "定盘来源", "全日来源类型"]]
    save("中国银行间质押式回购_全日DR007", rates)
    calendar = fixings.loc[rates["日期"].min():rates["日期"].max()].rename("FDR007").to_frame()
    chart = calendar.join(rates.set_index("日期")["DR007"], how="outer").reset_index()
    plot("全日DR007与上午FDR007", chart, "日期", [("DR007", "全日成交加权"), ("FDR007", "上午定盘")],
         "%（年化）", "来源：中国货币网及逐日标注的历史报道。缺少报价的交易日留空。", end=AS_OF)


def add_market_data(folder):
    stocks = pd.read_csv(folder / "stock.csv").rename(columns={"date": "日期", "close": "原始值"})
    stocks = stocks.loc[stocks["日期"].between("2026-12-17", "2026-12-18")].assign(
        指标="沪深300", 单位="指数点", 来源=STOCK_SOURCE,
    )
    official = json.loads((folder / "bond17q.raw").read_text(encoding="utf-8"))
    item = next(row for row in official if row["ycDefName"] == "中债国债收益率曲线")
    if item["worktime"] != "2026-12-17":
        raise ValueError("中债历史曲线未返回请求的日期")
    end17 = dict(item["seriesData"])[10.0]
    table = html(folder / "bond.raw").find("table")
    head, *details = [[cell.get_text(strip=True) for cell in row.find_all(["td", "th"])] for row in table.find_all("tr")]
    if not head[0].startswith("2026-12-18"):
        raise ValueError("中债日终页面日期与请求的日期不符")
    end18 = float(next(row for row in details if row[0] == "中债国债收益率曲线")[head.index("10年")])
    bonds = pd.DataFrame([
        {"日期": "2026-12-17", "原始值": end17, "来源": f"{BOND_QUERY}?workTime=2026-12-17&locale=cn_zh"},
        {"日期": "2026-12-18", "原始值": end18, "来源": BOND_CURRENT},
    ]).assign(指标="中债10年国债", 单位="%")
    combined = pd.concat([stocks, bonds], ignore_index=True).sort_values(["日期", "指标"])
    save("国内宏观发布市场窗口_行情补采", combined[["日期", "指标", "原始值", "单位", "来源"]])


def add_omo(folder):
    content = html(folder / "omo_dec18.raw").select_one("#zoom").get_text(" ", strip=True)
    operation = re.search(r"开展了(\d+)亿元隔夜逆回购", content)
    if not operation:
        raise ValueError("12月18日央行原公告未找到隔夜回购金额")
    amount = int(operation[1])
    operation_name = "央行常规逆回购_逐笔操作与到期日"
    ledger = load(operation_name)
    last = ledger["操作日"].eq("2026-12-17") & ledger["期限_天"].eq(1)
    maturity = int(ledger.loc[last, "操作量_亿元"].item())
    ledger.loc[last, "推算交易日到期日"] = "2026-12-18"
    save(operation_name, ledger)
    add_rows(operation_name, pd.DataFrame([{
        "操作日": "2026-12-18", "期限_天": 1, "操作量_亿元": amount,
        "名义到期日": "2026-12-19", "推算交易日到期日": None, "操作来源": OMO_NOTICE,
    }]), ["操作日", "期限_天"])
    daily = add_rows("央行常规逆回购_逐日投放到期净投放", pd.DataFrame([{
        "日期": "2026-12-18", "操作量_亿元": amount, "到期量_亿元": maturity,
        "净投放_亿元": amount - maturity, "到期量依据": "按已采到的到期操作本金推算，新华财经交叉核对",
        "操作公告": OMO_NOTICE, "到期量核对来源": DEC18_REPORT,
    }]), ["日期"])
    plot("常规逆回购与到期_日度测算", daily.loc[daily["日期"].ge("2026-09-16")], "日期",
         [("操作量_亿元", "操作"), ("到期量_亿元", "到期"), ("净投放_亿元", "净投放")],
         "亿元", "央行逐日公告及历史合同期次。部分到期日与新华财经报道核对。", 0, end=AS_OF)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    folder = parser.parse_args().source_dir
    event = revise_event_table()
    rates(folder)
    add_omo(folder)
    add_market_data(folder)
    markets = market_windows(event, folder, as_of=AS_OF, fx_file="fed_hist.raw")
    save("中国CPI_PMI_社融市场窗口", markets)
    release_charts(event, markets, kinds=("afre",))


if __name__ == "__main__":
    main()
