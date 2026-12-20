"""从下载的央行公告、统计附件和中国货币网快照生成数据与图表。"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup
import pandas as pd

from 整理补采数据 import HISTORY, plot
from 整理国内宏观发布事件 import release_charts


START = "2021-01"
END = "2026-12-17"
CFETS = "https://www.chinamoney.com.cn/chinese/mkdatapm/?tab=2"
CFETS_CHART = "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/currency/prr-chrt.csv"
DEC15_REPORT = "https://www.cnfin.com/hb-lb/detail/20261215/4509454_1.html"
DEC17_REPORT = "https://www.cnfin.com/kx/detail/20261217/4510230_1.html"
SEP2025_REPORT = "https://epaper.cs.com.cn/zgzqb/html/2025-09/30/nw.D110000zgzqb_20250930_2-A02.htm"
NUMBER = r"([−-]?\d+(?:\.\d+)?)"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def article(path):
    page = BeautifulSoup(path.read_bytes(), "html.parser", from_encoding="utf-8")
    body = page.select_one("#zoom")
    if body is None:
        raise ValueError(f"文章正文缺失 {path}")
    return page, body


def rows(table):
    return [[cell.get_text(" ", strip=True) for cell in row.find_all(["td", "th"])]
            for row in table.find_all("tr")]


def number(value):
    value = re.sub(r"[\s,亿元]", "", str(value)).replace("−", "-")
    return int(value) if re.fullmatch(r"-?\d+", value) else None


def save(name, frame):
    if frame.empty:
        raise ValueError(f"{name} 无数据")
    frame.to_csv(HISTORY / f"{name}.csv", index=False, encoding="utf-8-sig")


def period(title, date):
    match = re.search(r"(20\d{2})年(\d{1,2})月份?", title)
    if match:
        return f"{int(match[1]):04}-{int(match[2]):02}"
    return str(pd.Period(date, freq="M") - 1)


def captures(pattern, text):
    result = re.search(pattern, text)
    return tuple(float(item.replace("−", "-")) for item in result.groups()) if result else ()


def afre_release(source):
    records = []
    for date, url, title in read_json(source / "afre_press_links.json"):
        month = period(title, date)
        if month < START:
            continue
        page, body = article(source / "afre_press" / f"{url.split('/')[-2]}.raw")
        text = re.sub(r"\s+", "", body.get_text())
        for part, qualifier in [
            ("当月", rf"(?:{int(month[-2:])}月份?|当月)"),
            ("累计", r"(?:全年|前[一二三四五六七八九十\d]+(?:个?月|季度)|上半年|一季度|1[—–-]\d{1,2}月)"),
        ]:
            match = re.search(
                rf"(?<![\d前—–-]){qualifier}社会融资规模增量(?:累计)?(?:为|是)?{NUMBER}(万)?亿元",
                text,
            )
            if match:
                value = float(match[1].replace("−", "-")) * (10000 if match[2] else 1)
            else:
                value = None
            if part == "当月":
                monthly = round(value) if value is not None else None
            else:
                ytd = round(value) if value is not None else None
        stock = captures(rf"社会融资规模存量(?:为|达){NUMBER}万亿元[，,]同比(?:增长|增速为){NUMBER}%", text)
        stamp = ""
        for candidate in page.find_all(string=re.compile(rf"^\s*{date}\s+\d{{2}}:\d{{2}}")):
            match = re.search(rf"{date} \d{{2}}:\d{{2}}(?::\d{{2}})?", candidate)
            if match:
                stamp = match[0]
                break
        records.append({
            "统计月": month, "公告日期": date, "网页显示时间_北京时间": stamp,
            "当月增量_亿元": monthly, "累计增量_亿元": ytd,
            "期末存量_万亿元": stock[0] if stock else None,
            "存量同比_%": stock[1] if stock else None,
            "公告标题": title, "来源": url,
        })
    frame = pd.DataFrame(records).sort_values(["统计月", "公告日期", "公告标题"])
    save("中国社融_央行原始公告", frame)
    return frame


def afre_tables(source, release):
    urls = read_json(source / "vintage_sources.json")
    records = []
    for year in range(2020, 2027):
        flow_path = next(source.glob(f"afre_y{year}_0.xls*"))
        stock_path = next(source.glob(f"afre_y{year}_2.xls*"))
        flow = pd.read_excel(flow_path, header=None)
        flow = flow.loc[flow[0].astype(str).str.strip().str.fullmatch(rf"{year}\.\d{{1,2}}")]
        flow = pd.to_numeric(flow[1], errors="coerce").dropna()
        expected = 11 if year == 2026 else 12
        if len(flow) != expected:
            raise ValueError(f"{year} 增量表缺少月份 {len(flow)}")
        stock = pd.read_excel(stock_path, header=None)
        index = stock.index[stock[0].astype(str).str.contains(r"AFRE\s*\(Stock\)", case=False)][0]
        total = pd.to_numeric(stock.loc[index, 1:], errors="coerce")
        if total.notna().sum() != expected * 2:
            total = pd.to_numeric(stock.loc[index - 1, 1:], errors="coerce")
        if total.notna().sum() != expected * 2:
            raise ValueError(f"{year} 存量表缺少月份")
        for month, value in enumerate(flow, 1):
            records.append({
                "统计月": f"{year}-{month:02}", "增量_亿元": int(value),
                "期末存量_万亿元": total[month * 2 - 1], "存量同比_%": total[month * 2],
                "增量来源": urls[flow_path.name], "存量来源": urls[stock_path.name],
            })
    latest = pd.DataFrame(records)
    save("中国社融_央行现有月表", latest)
    vintage_path = HISTORY / "中国社融增量_历史版本.csv"
    if vintage_path.exists():
        earlier = pd.read_csv(vintage_path).query("版本 == '此前归档月表'")
    else:
        earlier = pd.read_csv(HISTORY / "中国社融增量_央行后续统计表.csv").rename(columns={
            "央行后续表_亿元": "增量_亿元", "央行后续表来源": "来源"
        }).assign(版本="此前归档月表")
    later = latest[["统计月", "增量_亿元", "增量来源"]].rename(columns={"增量来源": "来源"}).assign(版本="本次采集月表")
    first = release.dropna(subset=["当月增量_亿元"])[["统计月", "当月增量_亿元", "来源"]]
    first = first.rename(columns={"当月增量_亿元": "增量_亿元"}).assign(版本="原始公告当月值")
    initial_pdf = pd.DataFrame([{
        "统计月": "2025-01", "增量_亿元": 70567, "版本": "原始公告附件当月值",
        "来源": "https://www.pbc.gov.cn/eportal/fileDir/diaochatongjisi/resource/cms/2025/02/2025021419411722071.pdf",
    }])
    save("中国社融增量_历史版本", pd.concat([earlier, later, first, initial_pdf], ignore_index=True)
         .drop_duplicates().sort_values(["统计月", "版本", "来源"]))
    save("中国社融增量_央行后续统计表", latest.loc[latest["统计月"].ge(START), [
        "统计月", "增量_亿元", "增量来源",
    ]].rename(columns={"增量_亿元": "央行后续表_亿元", "增量来源": "央行后续表来源"}))
    plot("中国社融当月增量_央行统计表", latest, "统计月", [("增量_亿元", "当月增量")],
         "亿元", "来源：中国人民银行现有月表。图示自2021年起。", 0)
    plot("中国社融存量同比_央行统计表", latest, "统计月", [("存量同比_%", "存量同比")],
         "%", "来源：中国人民银行现有月表。图示自2021年起。")
    return latest, initial_pdf


def update_events(release, latest, initial_pdf):
    records = pd.read_csv(HISTORY / "中国CPI_PMI_社融发布事件.csv")
    first = release.dropna(subset=["当月增量_亿元"]).drop_duplicates("统计月").set_index("统计月")
    first = first[["当月增量_亿元", "来源"]].rename(columns={"当月增量_亿元": "增量_亿元"})
    first.update(initial_pdf.set_index("统计月"))
    first = pd.concat([first, initial_pdf.set_index("统计月").loc[lambda f: ~f.index.isin(first.index), ["增量_亿元", "来源"]]])
    latest = latest.set_index("统计月")
    for index, row in records.loc[records["指标代码"].eq("afre")].iterrows():
        month = row["统计月"]
        official = first.loc[month] if month in first.index else None
        initial = row["初值"]
        if official is not None:
            initial = official["增量_亿元"]
            records.loc[index, ["初值", "初值依据", "初值来源"]] = [
                initial, "央行原始公告当月值或当期附件", official["来源"],
            ]
        current = latest.at[month, "增量_亿元"]
        records.loc[index, ["后续可比值", "后续可比值来源", "后续值减初值"]] = [
            current, latest.at[month, "增量来源"], current - initial,
        ]
        records.at[index, "初值减预期"] = round(initial - row["事前预期"], 4)
        if pd.isna(row["修订值"]):
            records.at[index, "修订状态"] = (
                "现有月表与所录初值一致" if current == initial else "现有月表与所录初值有差异，未核实修订"
            )
    save("中国CPI_PMI_社融发布事件", records)
    markets = pd.read_csv(HISTORY / "中国CPI_PMI_社融市场窗口.csv")
    release_charts(records, markets, kinds=("afre",))


def dr_rates(source, fixings):
    frame = pd.read_csv(source / "dr_chart.raw", header=None, usecols=[0, 6, 7, 8])
    frame.columns = ["日期", "DR001", "DR007", "DR014"]
    frame = frame.dropna(subset=["DR007"]).sort_values("日期")
    frame = frame.loc[frame["日期"].lt(END)].copy()
    if frame["日期"].duplicated().any():
        raise ValueError("中国货币网日序列日期重复")
    frame = frame.merge(fixings[["日期", "FDR007"]], on="日期", how="left", validate="one_to_one")
    frame["DR007减FDR007_bp"] = ((frame["DR007"] - frame["FDR007"]) * 100).round(2)
    frame["全日行情来源"] = CFETS
    frame["全日数据接口"] = CFETS_CHART
    frame["定盘来源"] = "https://www.chinamoney.com.cn/chinese/bkfrr/"
    save("中国银行间质押式回购_全日DR007", frame)
    plot("全日DR007与上午FDR007", frame, "日期", [("DR007", "全日成交加权"), ("FDR007", "上午定盘")],
         "%（年化）", "来源：中国货币网。只绘制本次获得的全日行情区间。")


def monthly_operations(source):
    records = []
    for title, url in read_json(source / "omo_month_links.json"):
        page, body = article(source / f"omo_month_{url.split('/')[-2]}.raw")
        date = page.find("meta", attrs={"name": "PubDate"})
        category = ""
        for cells in rows(body.find("table"))[1:]:
            if len(cells) == 5:
                category, *cells = cells
            tool, credit, debit, net = cells
            tool = re.sub(r"\s+", "", tool)
            credit, debit, net = map(number, (credit, debit, net))
            calculated = credit - debit if credit is not None and debit is not None else None
            if calculated is not None and calculated != net:
                raise ValueError(f"{title} {tool} 录入净额与央行披露不一致")
            records.append({
                "统计月": period(title, ""), "发布日": date["content"] if date else "",
                "工具类型": category, "工具名称": tool,
                "投放_亿元": credit, "回笼_亿元": debit,
                "计算净投放_亿元": calculated, "央行披露净投放_亿元": net, "来源": url,
            })
    frame = pd.DataFrame(records).sort_values(["统计月", "工具类型", "工具名称"])
    save("央行各项工具_月度流动性投放", frame)
    return frame


def regular_operations(source):
    operations = []
    calendar = set()
    sources = {}
    for date, url, title in read_json(source / "omo_links.json"):
        _, body = article(source / "omo_articles" / f"{url.split('/')[-2]}.raw")
        text = re.sub(r"\s+", "", body.get_text())
        if "逆回购" not in text or ("操作情况" not in text and "不开展" not in text and "未开展" not in text):
            continue
        calendar.add(date)
        sources[date] = url
        by_term = {}
        for table in body.find_all("table"):
            header, *details = rows(table)
            header = [re.sub(r"\s+", "", value) for value in header]
            amount_field = next((field for field in ("中标量", "操作量", "交易量") if field in header), None)
            if "期限" not in header or not amount_field:
                continue
            for detail in details:
                term = re.sub(r"\s+", "", detail[header.index("期限")])
                term_match = re.fullmatch(r"(7|14|28)天", term)
                days = 1 if term == "隔夜" else int(term_match[1]) if term_match else None
                amount = number(detail[header.index(amount_field)])
                if days and amount is not None and "买断式逆回购" not in text:
                    by_term[days] = amount
        for amount in re.findall(r"开展了?(\d+)亿元隔夜逆回购操作", text):
            by_term.setdefault(1, int(amount))
        for amount, days in re.findall(r"开展了?(\d+)亿元(7|14|28)天期逆回购操作", text):
            by_term.setdefault(int(days), int(amount))
        operations.extend((date, days, amount, url) for days, amount in by_term.items())
    return operations, calendar, sources


def tender_operations(source, dates, regular):
    regular_days = {(date, days) for date, days, *_ in regular}
    buyout = []
    for _, url in read_json(source / "tender_links.json"):
        _, body = article(source / f"tender_{url.split('/')[-2]}.raw")
        text = re.sub(r"\s+", "", body.get_text())
        match = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日[，,]?中国人民银行将.*?开展(\d+)亿元", text)
        if not match:
            continue
        year, month, day, amount = map(int, match.groups())
        date = f"{year:04}-{month:02}-{day:02}"
        if date > END:
            continue
        if "买断式逆回购" not in text:
            term = re.search(r"(7|14|28)天期逆回购", text)
            if term and (date, int(term[1])) not in regular_days:
                regular.append((date, int(term[1]), amount, url))
                regular_days.add((date, int(term[1])))
            continue
        end = re.search(r"到期日(?:为|是)(20\d{2})年(\d{1,2})月(\d{1,2})日", text)
        term = re.search(r"期限为(\d+)个?月[（(](\d+)天", text)
        slots = [(*map(int, term.groups()), amount)] if term else [
            tuple(map(int, slot)) for slot in re.findall(r"(\d+)个月[（(](\d+)天[）)](\d+)亿元", text)
        ]
        if sum(slot[2] for slot in slots) != amount:
            raise ValueError(f"买断式逆回购各期限与公告总量不符 {date} {url}")
        for months, days, volume in slots:
            raw_due = (pd.Timestamp(*map(int, end.groups())) if end else
                       pd.Timestamp(date) + pd.Timedelta(days=days))
            index = dates.searchsorted(raw_due)
            maturity = dates[index].strftime("%Y-%m-%d") if index < len(dates) else ""
            buyout.append({
                "操作日": date, "期限_月": months, "期限_天": days, "招标规模_亿元": volume,
                "名义到期日": raw_due.date(), "推算交易日到期日": maturity,
                "名义到期日依据": "原公告" if end else "按公告期限推算", "招标来源": url,
            })
    for date, volume in [("2025-09-22", 3000), ("2025-09-26", 6000)]:
        if (date, 14) not in regular_days:
            regular.append((date, 14, volume, SEP2025_REPORT))
    tenders = pd.DataFrame(buyout).sort_values(["操作日", "期限_月"])
    save("央行买断式逆回购_招标与到期日", tenders)
    sample_dates = sorted(set(tenders["操作日"]) | set(tenders["推算交易日到期日"]) - {""})
    credits = tenders.groupby("操作日")["招标规模_亿元"].sum()
    debits = tenders.groupby("推算交易日到期日")["招标规模_亿元"].sum()
    sample = pd.DataFrame({"日期": [date for date in sample_dates if date >= "2025-06-01"]})
    sample["招标投放_亿元"] = sample["日期"].map(credits).fillna(0).astype(int)
    sample["推算到期_亿元"] = sample["日期"].map(debits).fillna(0).astype(int)
    sample["净投放_亿元"] = sample["招标投放_亿元"] - sample["推算到期_亿元"]
    sample["到期覆盖"] = sample["日期"].map(
        lambda date: "起始公告前发行可能尚未计入" if date < "2025-12-16" else "按已采到的招标期限推算"
    )
    sample["投放来源"] = sample["日期"].map(tenders.groupby("操作日")["招标来源"].agg(lambda links: " | ".join(dict.fromkeys(links))))
    sample["到期来源"] = sample["日期"].map(tenders.groupby("推算交易日到期日")["招标来源"].agg(lambda links: " | ".join(dict.fromkeys(links))))
    save("央行买断式逆回购_投放到期净投放", sample)
    return regular


def daily_operations(source, monthly, fixings):
    operations, calendar, sources = regular_operations(source)
    dates = sorted(set(fixings["日期"]) | calendar)
    dates = pd.DatetimeIndex([date for date in dates if date <= END])
    operations = tender_operations(source, dates, operations)
    credits = Counter()
    debits = Counter()
    ledger = []
    for date, days, amount, url in sorted(operations):
        contract_date = pd.Timestamp(date) + pd.Timedelta(days=days)
        index = dates.searchsorted(contract_date)
        maturity = dates[index].strftime("%Y-%m-%d") if index < len(dates) else ""
        credits[date] += amount
        if maturity:
            debits[maturity] += amount
        ledger.append({
            "操作日": date, "期限_天": days, "操作量_亿元": amount, "名义到期日": contract_date.date(),
            "推算交易日到期日": maturity, "操作来源": url,
        })
    save("央行常规逆回购_逐笔操作与到期日", pd.DataFrame(ledger))
    validation = {"2026-12-15": (3190, DEC15_REPORT), "2026-12-17": (535, DEC17_REPORT)}
    records = []
    for day in dates.strftime("%Y-%m-%d"):
        if day < "2025-01-01":
            continue
        official_maturity, link = validation.get(day, (None, ""))
        amount = credits[day] if day in credits or day in calendar else None
        past_amount = debits[day]
        maturity = official_maturity if official_maturity is not None else past_amount
        records.append({
            "日期": day, "操作量_亿元": amount, "到期量_亿元": maturity,
            "净投放_亿元": amount - maturity if amount is not None else None,
            "到期量依据": "新华财经当日报道" if link else "按已采到的到期操作本金推算",
            "操作公告": sources.get(day, ""), "到期量核对来源": link,
        })
    daily = pd.DataFrame(records)
    save("央行常规逆回购_逐日投放到期净投放", daily)
    comparison = compare_months(monthly, ledger)
    comparison["投放差额_亿元"] = comparison["操作量_亿元"] - comparison["投放_亿元"]
    comparison["回笼差额_亿元"] = comparison["到期量_亿元"] - comparison["回笼_亿元"]
    save("央行常规逆回购_逐日汇总与月表核对", comparison)
    plot("央行月表中的可比期限逆回购投放与回笼", comparison, "统计月",
         [("投放_亿元", "投放"), ("回笼_亿元", "回笼"), ("央行披露净投放_亿元", "净投放")],
         "亿元", "来源：中国人民银行月表。各月涵盖期限随统计分类变化，见月度核对表。", 0)
    applicable = daily.loc[daily["日期"].ge("2026-09-16")]
    plot("常规逆回购与到期_日度测算", applicable, "日期",
         [("操作量_亿元", "操作"), ("到期量_亿元", "到期"), ("净投放_亿元", "净投放")],
         "亿元", "逐日公告配对期次推算。缺少公告的日期留空，月度核对差异见对照表。", 0)
    groups = monthly.pivot_table(index="统计月", columns="工具类型", values="央行披露净投放_亿元",
                                 aggfunc=lambda values: values.sum(min_count=1)).reset_index()
    plot("央行各类工具月度净投放", groups, "统计月",
         [(field, field) for field in groups.columns if field != "统计月"], "亿元",
         "来源：中国人民银行月表。按各类已披露净额求和，未披露项目保留缺值。", 0)


def compare_months(monthly, ledger):
    tools = {"短期逆回购": (1, 7, 14, 28), "7天期逆回购": (7,),
             "隔夜、7天期逆回购": (1, 7), "隔夜逆回购": (1,)}
    selected = monthly.loc[monthly["工具名称"].isin(tools)].copy()
    operations = pd.DataFrame(ledger)
    for index, row in selected.iterrows():
        month = row["统计月"]
        relevant = operations.loc[operations["期限_天"].isin(tools[row["工具名称"]])]
        credit = relevant.loc[relevant["操作日"].str.startswith(month), "操作量_亿元"].sum()
        debit = relevant.loc[relevant["推算交易日到期日"].str.startswith(month), "操作量_亿元"].sum()
        selected.loc[index, ["操作量_亿元", "到期量_亿元", "净投放_亿元"]] = [credit, debit, credit - debit]
    return selected.drop(columns=["工具类型", "计算净投放_亿元"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    source = parser.parse_args().source_dir
    release = afre_release(source)
    latest, initial_pdf = afre_tables(source, release)
    update_events(release, latest, initial_pdf)
    fixings = pd.read_csv(HISTORY / "中国银行间回购定盘利率_FR与FDR.csv")
    dr_rates(source, fixings)
    daily_operations(source, monthly_operations(source), fixings)


if __name__ == "__main__":
    main()
