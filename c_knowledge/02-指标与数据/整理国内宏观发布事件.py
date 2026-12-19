"""Build the release ledger, event windows and charts from public source snapshots."""
import argparse
import json
import re
from pathlib import Path

import fitz
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "历史数据"
PLOTS = ROOT / "图表"
START, END = "2021-01", "2026-11"
AS_OF = pd.Timestamp("2026-12-17 23:59:59")
NBS = "https://data.stats.gov.cn/dg/website/page.html"
CALENDAR = {
    "cpi": ("全国CPI同比", 459, "https://cn.investing.com/economic-calendar/cpi-459", "%"),
    "pmi": ("官方制造业PMI", 594, "https://cn.investing.com/economic-calendar/manufacturing-pmi-594", "指数点"),
    "afre": ("当月社融增量", 1919, "https://cn.investing.com/economic-calendar/tng-ngn-sch-ti-tr-x-hi-ca-trung-quc-1919", "亿元人民币"),
}
NBS_SERIES = {
    "cpi": "中国CPI同比_国家统计局",
    "pmi": "中国制造业PMI_国家统计局",
}
AFRE_TABLES = {
    2021: "https://www.pbc.gov.cn/diaochatongjisi/fileDir/resource/cms/2022/03/2022031709275038641.pdf",
    2022: "https://www.pbc.gov.cn/diaochatongjisi/fileDir/resource/cms/2024/01/2024011510325118235.pdf",
    2023: "https://www.pbc.gov.cn/eportal/fileDir/diaochatongjisi/resource/cms/2024/02/2024021917193146513.pdf",
    2024: "https://www.pbc.gov.cn/diaochatongjisi/attachDir/2025/11/2025111416251551316.pdf",
    2025: "https://www.pbc.gov.cn/diaochatongjisi/attachDir/2025/11/2025111913535757500.pdf",
}
FED_FX = "https://www.federalreserve.gov/RELEASES/H10/hist/dat00_ch.htm"
AFRE_INITIAL = {
    "2024-04": (-1987, "https://www.cls.cn/detail/1673796", "发布后同期报道转引"),
    "2025-01": (70567, "https://www.pbc.gov.cn/eportal/fileDir/diaochatongjisi/resource/cms/2025/02/2025021419411722071.pdf", "人民银行当期统计表"),
    "2026-07": (14017, "https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/search/rptid/840097573586/index.phtml", "发布后同期研究报告转引"),
    "2026-08": (16577, "https://pdf.dfcfw.com/pdf/H3_AP202609171829485544_1.pdf", "发布后同期研究报告转引"),
    "2026-11": (16011, "https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/lastest/rptid/850618240555/index.phtml", "发布日研究报告转引"),
}
AFRE_FORECASTS = {
    "2024-04": (10100, "同期财经报道转引预期", "https://www.cls.cn/detail/1673796"),
    "2024-05": (19500, "研报转引Wind一致预期", "https://pdf.dfcfw.com/pdf/H3_AP202406171636463177_1.pdf#page=4"),
    "2024-06": (36000, "财新15家机构调查均值", "https://finance.caixin.com/m/2024-07-12/102215291.html"),
    "2025-11": (21800, "研报转引Wind 16家机构中位数", "https://stock.stockstar.com/JC2025121500014287.shtml"),
}
plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "DejaVu Sans"], "axes.unicode_minus": False})


def write_csv(name, frame):
    frame.to_csv(HISTORY / f"{name}.csv", index=False, encoding="utf-8-sig")


def local_time(value):
    return pd.Timestamp(value).tz_convert("Asia/Shanghai").tz_localize(None)


def calendar_entries(folder, kind):
    _, event_id, _, _ = CALENDAR[kind]
    page = BeautifulSoup((folder / f"invest_{kind}.raw").read_bytes(), "lxml")
    state = json.loads(page.find("script", id="__NEXT_DATA__").string)["props"]["pageProps"]["state"]
    rows = {}
    for entry in state["economicCalendarEventStore"]["occurrences"]:
        if entry["event_id"] != event_id or entry.get("actual") is None:
            continue
        stamp = local_time(entry["occurrence_time"])
        if stamp > AS_OF:
            continue
        period = stamp.to_period("M") - int(kind != "pmi")
        reference = entry.get("reference_period")
        if reference:
            months = "一 二 三 四 五 六 七 八 九 十 十一 十二".split()
            month = months.index(reference.removesuffix("月")) + 1
            if month != period.month:
                if kind == "pmi" and month == (period - 1).month:
                    period -= 1
                else:
                    raise ValueError(f"日历期次与发布日期无法匹配 {kind} {stamp} {reference}")
        key = str(period)
        if key in rows:
            previous = rows[key]
            if previous["actual"] != entry["actual"]:
                raise ValueError(f"同一期有多个不同实际值 {kind} {key}")
            if previous.get("reference_period") and previous.get("forecast") is not None:
                continue
        rows[key] = entry
    return rows


def number(value, scale=1):
    return None if value is None else value * scale


def table_rows(table):
    return [
        [re.sub(r"\s+", "", tag.get_text()) for tag in row.find_all(["th", "td"], recursive=False)]
        for row in table.find_all("tr")
    ]


def nbs_article(folder, kind, key, url, title):
    path = folder / f"article_{kind}_{key}.raw"
    if not path.exists():
        return {}
    doc = BeautifulSoup(path.read_bytes(), "lxml")
    meta = doc.find("meta", attrs={"name": re.compile("^PubDate$", re.I)})
    published_text = meta["content"] if meta else ""
    if not published_text:
        heading = doc.select_one(".detail-title")
        if heading:
            stamp = re.search(r"\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}", heading.get_text(" ", strip=True))
            if stamp:
                published_text = stamp[0]
    published = pd.to_datetime(published_text, errors="coerce")
    # Archived pages can carry the site migration time. The reference month bounds it.
    period = pd.Period(key, "M")
    if pd.notna(published) and published.to_period("M") not in (period, period + 1):
        published = pd.NaT
    result = {"published": published, "url": url, "title": title, "details": {}}
    tables = [table_rows(table) for table in doc.find_all("table")]
    if kind == "cpi":
        headline = re.search(r"居民消费价格同比(?:上涨|上升|下降)([\d.]+)%", title)
        if headline:
            result["value"] = float(headline[1]) * (-1 if "下降" in headline[0] else 1)
        elif "居民消费价格同比持平" in title:
            result["value"] = 0.0
        for table in tables:
            headline_row = next((row for row in table if row and row[0] == "居民消费价格" and len(row) >= 3), None)
            if not headline_row:
                continue
            result["value"] = float(headline_row[2])
            for row in table:
                if len(row) < 3 or not row[0]:
                    continue
                yoy = pd.to_numeric(row[2], errors="coerce")
                mom = pd.to_numeric(row[1], errors="coerce")
                if pd.notna(yoy) or pd.notna(mom):
                    item = re.sub(r"^(?:其中[：:]|[一二三四五六七八]、)", "", row[0])
                    result["details"][item] = {"环比%": mom, "同比%": yoy}
            break
        text = re.sub(r"\s+", "", doc.get_text())
        sections = re.search(r"各类商品及服务价格同比变动情况(.*?)各类商品及服务价格环比变动情况(.*?)居民消费价格主要数据", text)
        if sections:
            result["contributions"] = []
            pattern = re.compile(
                r"(?:^|[，。；：、])([\u4e00-\u9fff]+?)价格(?:同比|环比)?(?:上涨|下降|上升|下跌)"
                r"[\d.]+[%％]，?影响CPI(?:[（(][^）)]*[）)])?(上涨|下降|上升|下跌)约?([\d.]+)个百分点"
            )
            for label, section in zip(("同比", "环比"), sections.groups()):
                for item, direction, quantity in pattern.findall(section):
                    sign = -1 if direction in ("下降", "下跌") else 1
                    result["contributions"].append({
                        "统计月": key, "频率": label, "项目": item, "影响_百分点": sign * float(quantity), "来源": url
                    })
        return result

    main = ["制造业PMI", "生产", "新订单", "原材料库存", "从业人员", "供应商配送时间"]
    extra = ["新出口订单", "进口", "采购量", "主要原材料购进价格", "出厂价格", "产成品库存", "在手订单", "生产经营活动预期"]
    target = f"{period.year}年{period.month}月"
    for table in tables:
        row = next((r for r in table if r and r[0] == target), [])
        headers = "".join("".join(r) for r in table[:5])
        if len(row) == len(main) + 1 and "原材料库存" in headers and "PMI" in headers.upper():
            result["details"].update(zip(main, map(float, row[1:])))
        if len(row) in (len(extra), len(extra) + 1) and "新出口订单" in headers and "采购量" in headers:
            result["details"].update(zip(extra, map(float, row[1:])))
    if "制造业PMI" in result["details"]:
        result["value"] = result["details"]["制造业PMI"]
    else:
        text = re.sub(r"\s+", "", doc.get_text())
        value = re.search(r"制造业采购经理指数[（(]PMI[）)]为([\d.]+)", text)
        if value:
            result["value"] = float(value[1])
    return result


def official_afre(folder):
    result = []
    for year, source in AFRE_TABLES.items():
        path = folder / f"afre_vintage_{year}.pdf"
        if not path.exists():
            continue
        with fitz.open(path) as pdf:
            words = pdf[0].get_text("words")
        for word in words:
            if not re.fullmatch(fr"{year}\.\d{{2}}", word[4]):
                continue
            row = sorted((w for w in words if abs(w[1] - word[1]) < 4 and w[0] > word[0]), key=lambda w: w[0])
            if row and re.fullmatch(r"-?\d+", row[0][4]):
                result.append({"统计月": word[4].replace(".", "-"), "央行后续表_亿元": int(row[0][4]), "央行后续表来源": source})
    return pd.DataFrame(result).set_index("统计月", verify_integrity=True)


def event_ledger(folder):
    urls = json.loads((folder / "nbs_links.json").read_text(encoding="utf-8"))
    extra = folder / "nbs_links_2021.json"
    if extra.exists():
        urls.update(json.loads(extra.read_text(encoding="utf-8")))
    afre = official_afre(folder)
    write_csv("中国社融增量_央行后续统计表", afre.reset_index())
    rows, cpi, pmi, contributions = [], [], [], []
    periods = pd.period_range("2020-12", END, freq="M").astype(str)
    for kind, (name, _, url, unit) in CALENDAR.items():
        entries = calendar_entries(folder, kind)
        latest = {}
        if kind in NBS_SERIES:
            series = pd.read_csv(HISTORY / f"{NBS_SERIES[kind]}.csv")
            latest = series.assign(period=series["日期"].str[:7]).set_index("period")["值"].to_dict()
        previous_initial = None
        for key in periods:
            entry = entries.get(key, {})
            link = urls.get(f"{kind}|{key}")
            official = nbs_article(folder, kind, key, *link) if link else {}
            scale = 10 if kind == "afre" else 1
            display = number(entry.get("actual"), scale)
            expected = number(entry.get("forecast"), scale)
            forecast_type = "经济日历归档" if expected is not None else ""
            forecast_url = url if expected is not None else ""
            if expected is None and kind == "afre" and key in AFRE_FORECASTS:
                expected, forecast_type, forecast_url = AFRE_FORECASTS[key]
            prior = number(entry.get("previous"), scale)
            initial = official.get("value", display)
            initial_url = official["url"] if "value" in official else url if entry else ""
            initial_type = "统计局原始发布" if "value" in official else "日历归档"
            if kind == "afre" and key in AFRE_INITIAL:
                initial, initial_url, initial_type = AFRE_INITIAL[key]
            stamp = official.get("published", pd.NaT)
            calendar_stamp = local_time(entry["occurrence_time"]) if entry else pd.NaT
            best_stamp = stamp if pd.notna(stamp) else calendar_stamp
            time_type = "官方网页" if pd.notna(stamp) else "经济日历归档" if entry else "未取得"
            event_url = official.get("url", url if entry else "")
            published_day = best_stamp.date().isoformat() if pd.notna(best_stamp) else ""
            matching_time = best_stamp
            if kind == "afre" and key == "2024-04":
                published_day = "2024-05-11"
                best_stamp = pd.NaT
                matching_time = pd.Timestamp("2024-05-11 17:28")
                time_type = "当日报道核实日期，采用报道时间作匹配上界"
                event_url = "https://www.cls.cn/detail/1673601"
            recent = latest.get(key)
            recent_url = NBS if recent is not None else ""
            if kind == "afre" and key in afre.index:
                recent, recent_url = afre.loc[key]
            comparison = None if initial is None or recent is None else round(recent - initial, 4)
            revised, revision_url = None, ""
            next_entry = entries.get(str(pd.Period(key, "M") + 1), {})
            vendor_revision, vendor_revision_date = None, pd.NaT
            if (entry and next_entry.get("previous_revised_from") is not None
                    and next_entry["previous_revised_from"] == entry["actual"]):
                vendor_revision = number(next_entry.get("previous"), scale)
                vendor_revision_date = local_time(next_entry["occurrence_time"])
            if comparison is None:
                status = "日历标记修订，缺央行后续表验证" if vendor_revision is not None else (
                    "缺可比后续值" if recent is None else "缺初值"
                )
            elif comparison == 0:
                status = "取得的两个版本一致"
            elif initial_type == "人民银行当期统计表":
                revised, revision_url = recent, recent_url
                status = "央行当期表与后续表确认同月数值变化"
            elif vendor_revision is not None and abs(recent - vendor_revision) <= 100:
                revised, revision_url = recent, recent_url
                status = "日历标记上期修订，央行后续表支持其方向及量级"
            elif kind == "afre" and abs(comparison) <= 50:
                status = "小差额可能来自日历取整"
            elif kind == "afre":
                status = "后续表与日历有差额，修订公告待核"
            else:
                status = "原始发布与现行库有差额，修订公告待核"
            rows.append({
                "指标代码": kind, "指标": name, "统计月": key, "单位": unit,
                "发布日期_北京时间": published_day, "发布时间_北京时间": best_stamp,
                "市场匹配时点_北京时间": matching_time, "发布时间依据": time_type,
                "官方网页时间_北京时间": stamp, "日历时间_北京时间": calendar_stamp,
                "前值": prior if prior is not None else previous_initial,
                "前值依据": "该期日历显示" if prior is not None else "上期已保存初值" if previous_initial is not None else "",
                "日历对上期修订标记": entry.get("revised_to_previous"),
                "日历所示本期修订值": vendor_revision,
                "日历所示本期修订记录时间_北京时间": vendor_revision_date,
                "事前预期": expected, "预期口径": forecast_type, "初值": initial, "初值依据": initial_type if initial is not None else "",
                "日历公布值": display, "后续可比值": recent, "后续值减初值": comparison,
                "修订值": revised, "修订状态": status, "修订来源": revision_url,
                "初值减预期": None if initial is None or expected is None else round(initial - expected, 4),
                "事件来源": event_url, "初值来源": initial_url, "预期来源": forecast_url,
                "日历来源": url if entry else "", "后续可比值来源": recent_url,
            })
            if kind == "cpi":
                cpi.extend({"统计月": key, "项目": item, **data, "来源": official["url"]}
                           for item, data in official.get("details", {}).items())
                contributions.extend(official.get("contributions", []))
            if kind == "pmi" and official.get("details"):
                pmi.append({"统计月": key, **official["details"], "来源": official["url"]})
            previous_initial = initial
    event = pd.DataFrame(rows).query("统计月 >= @START").reset_index(drop=True)
    cpi = pd.DataFrame(cpi).query("统计月 >= @START")
    pmi = pd.DataFrame(pmi).query("统计月 >= @START")
    write_csv("中国CPI分类价格_原始发布", cpi)
    write_csv("中国制造业PMI分项_原始发布", pmi)
    write_csv("中国CPI公报分项贡献_原始发布", pd.DataFrame(contributions).drop_duplicates().query("统计月 >= @START"))
    component_charts(cpi, pmi)
    return event


def component_charts(cpi, pmi):
    from 整理补采数据 import plot

    prices = cpi.loc[cpi["项目"].isin(["食品", "非食品", "服务"])].pivot(
        index="统计月", columns="项目", values="同比%"
    ).reset_index()
    plot("中国CPI食品非食品与服务同比", prices, "统计月", [(name, name) for name in ("食品", "非食品", "服务")],
         "%", "国家统计局逐月发布原表。各项目同比为对应分类价格增速。", 0)
    fields = ["生产", "新订单", "新出口订单", "从业人员"]
    plot("中国制造业PMI生产订单与就业分项", pmi, "统计月", [(name, name) for name in fields],
         "指数点", "国家统计局逐月发布原表。虚线为50。", 50)


def market_windows(event, folder, *, as_of=AS_OF, fx_file="fed_h10.raw"):
    stocks = pd.read_csv(HISTORY / "沪深300股指期货收盘基差.csv").set_index("date")["沪深300指数收盘点位"]
    yields = pd.read_csv(HISTORY / "中债三类收益率曲线_日度.csv")
    yields = yields.loc[yields["曲线名称"].eq("中债国债收益率曲线")].set_index("日期")["10年"]
    extra_path = HISTORY / "国内宏观发布市场窗口_行情补采.csv"
    if extra_path.is_file():
        extra = pd.read_csv(extra_path)
        stock_extra = extra.loc[extra["指标"].eq("沪深300")].set_index("日期")["原始值"]
        yield_extra = extra.loc[extra["指标"].eq("中债10年国债")].set_index("日期")["原始值"]
        stocks = stocks.combine_first(stock_extra)
        yields = yields.combine_first(yield_extra)
    page = BeautifulSoup((folder / fx_file).read_bytes(), "lxml")
    fx = []
    for tag in page.find_all("tr"):
        cells = [cell.get_text(strip=True) for cell in tag.find_all(["td", "th"])]
        if len(cells) == 2 and re.fullmatch(r"\d{1,2}-[A-Z]{3}-\d{2}", cells[0].upper()):
            date = pd.to_datetime(cells[0], format="%d-%b-%y").date().isoformat()
            value = pd.to_numeric(cells[1], errors="coerce")
            if "2021-01-01" <= date <= as_of.date().isoformat() and pd.notna(value):
                fx.append({"日期": date, "美元兑人民币_纽约午间": value, "来源": FED_FX})
    fx = pd.DataFrame(fx).sort_values("日期")
    write_csv("美元兑人民币_美联储纽约午间即期", fx)
    quotes = [
        ("沪深300", stocks, "Asia/Shanghai", "15:00:00", "%"),
        ("中债10年国债", yields, "Asia/Shanghai", "17:30:00", "bp"),
        ("美元兑人民币纽约午间", fx.set_index("日期", verify_integrity=True)["美元兑人民币_纽约午间"],
         "America/New_York", "12:00:00", "%"),
    ]
    assets = []
    for asset, values, zone, cutoff, unit in quotes:
        values = values.dropna().sort_index()
        values = values.loc[values.index <= as_of.date().isoformat()]
        quotes_bjt = pd.to_datetime(values.index + " " + cutoff).tz_localize(zone).tz_convert("Asia/Shanghai").tz_localize(None)
        assets.append((asset, values, quotes_bjt, unit))
    rows = []
    for item in event.to_dict("records"):
        stamp = item["市场匹配时点_北京时间"]
        if pd.isna(stamp):
            continue
        row = {field: item[field] for field in (
            "指标代码", "指标", "统计月", "发布日期_北京时间", "发布时间_北京时间", "市场匹配时点_北京时间", "发布时间依据"
        )}
        for asset, values, quotes_bjt, unit in assets:
            position = quotes_bjt.searchsorted(stamp, side="right")
            if position == 0:
                continue
            baseline = values.iloc[position - 1]
            row[f"{asset}_基准北京时间"] = quotes_bjt[position - 1]
            for count in (1, 2, 5):
                i = position + count - 1
                if i >= len(values):
                    continue
                change = values.iloc[i] - baseline if unit == "bp" else values.iloc[i] / baseline - 1
                row[f"{asset}_观察{count}北京时间"] = quotes_bjt[i]
                row[f"{asset}变动_{count}日{unit}"] = round(change * 100, 4)
        rows.append(row)
    return pd.DataFrame(rows)


def release_charts(event, markets, kinds=CALENDAR):
    for kind, (label, _, _, unit) in CALENDAR.items():
        if kind not in kinds:
            continue
        row = event.loc[event["指标代码"].eq(kind)]
        dates = pd.to_datetime(row["统计月"])
        figure, (upper, lower) = plt.subplots(2, 1, figsize=(10.5, 6.4), sharex=True,
                                             gridspec_kw={"height_ratios": [2, 1]})
        upper.plot(dates, row["初值"], color="#195c78", label="初值", linewidth=1.5, marker=".", markersize=3)
        upper.plot(dates, row["事前预期"], color="#ae612f", label="事前预期", linestyle="--", linewidth=1.1)
        if kind == "afre":
            upper.scatter(dates, row["后续可比值"], s=11, color="#2f7a61", label="央行后续表")
        upper.set(ylabel=unit, title=f"中国{label}发布记录")
        upper.legend(frameon=False, ncol=3)
        lower.bar(dates, row["初值减预期"], width=17, color="#477f98")
        lower.axhline(0, color="#81888c", linewidth=.8)
        lower.set_ylabel("初值减预期（百分点）" if kind == "cpi" else "初值减预期")
        for axis in (upper, lower):
            axis.grid(axis="y", alpha=.2)
        figure.tight_layout()
        figure.savefig(PLOTS / f"中国{label}_发布与预期.png", dpi=145)
        plt.close(figure)

    merged = event.merge(markets, on=["指标代码", "统计月"], validate="one_to_one")
    figure, axes = plt.subplots(3, 3, figsize=(13, 8.4))
    for r, (kind, (label, _, _, unit)) in enumerate(CALENDAR.items()):
        data = merged.loc[merged["指标代码"].eq(kind)]
        for c, (column, heading) in enumerate((
            ("沪深300变动_1日%", "沪深300 %"),
            ("中债10年国债变动_1日bp", "10年期国债收益率 bp"),
            ("美元兑人民币纽约午间变动_1日%", "美元兑人民币纽约午间 %"),
        )):
            axis = axes[r, c]
            axis.scatter(data["初值减预期"], data[column], s=14, alpha=.55, color="#245f76")
            axis.axhline(0, linewidth=.6, color="#8a9093")
            axis.axvline(0, linewidth=.6, color="#8a9093")
            difference_unit = "百分点" if kind == "cpi" else unit
            axis.set(title=heading if r == 0 else None, xlabel=f"{label}预期差（{difference_unit}）" if c == 1 else "")
    figure.suptitle("宏观数据发布后各市场首次观测的变动")
    figure.text(.08, .025, "点为观测窗口内的同期变动。缺失值不绘制。", fontsize=9)
    figure.tight_layout(rect=(0, .045, 1, .96))
    figure.savefig(PLOTS / "中国CPI_PMI_社融发布后市场窗口.png", dpi=145)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    inputs = parser.parse_args().source_dir
    ledger = event_ledger(inputs)
    prices = market_windows(ledger, inputs)
    release_charts(ledger, prices)
    write_csv("中国CPI_PMI_社融发布事件", ledger)
    write_csv("中国CPI_PMI_社融市场窗口", prices)
