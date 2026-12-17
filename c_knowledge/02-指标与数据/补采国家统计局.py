"""Download documented NBS series and keep official identifiers with each observation."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
URL = "https://data.stats.gov.cn/dg/website/publicrelease/web/external/stream/esData"
SERIES = [
    ("中国城镇调查失业率", "ee3b7046b390415b9b7745e3d16f6052", "3888eac6062945a79c8a27e5f13d4953", "全国城镇调查失业率", "%", "M"),
    ("中国制造业PMI", "93ffbb1aa85740d3aa2618371508b606", "a09aa989bdcf4cffa2021795722eb916", "制造业采购经理指数", "%", "M"),
    ("中国制造业PMI新订单", "93ffbb1aa85740d3aa2618371508b606", "4151df33b53f4d02ae9f51fe402f1a50", "新订单指数", "%", "M"),
    ("中国非制造业商务活动指数", "7a64a6e25aec4a8e9dde044ecd9e2cce", "88a150208f6e4a1db8babe41ae700f66", "非制造业商务活动指数", "%", "M"),
    ("中国综合PMI产出指数", "455378e1c3264a32875768a35ba5de76", "55cdc89fa122446aa263912bdf14a540", "综合PMI产出指数", "%", "M"),
    ("中国财政收入累计同比", "0083b57bb6b44d4d964b87a89192344e", "03e60611a6be446099bef411599bceb0", "国家财政收入累计增长", "%", "M"),
    ("中国财政支出累计同比", "37564a0046c14c059382e3ad26a0d94f", "8dc84fd764df46a294e54a7662b1a38a", "国家财政支出", "%", "M"),
    ("中国新建商品房销售面积累计", "0ae633cdb85f4a8397650831b2b27e50", "d353226cf0434c929b6299f8d4987754", "新建商品房销售面积累计值", "万平方米", "M"),
    ("中国房屋新开工面积累计", "cac0766314e045ea82f69886aabd31b0", "17660a75e3494e389bad3658ff124995", "房地产新开工施工面积累计值", "万平方米", "M"),
    ("中国居民人均可支配收入累计", "ec2d57ed282f456e8d025aff035b4fad", "bb5699c5ad534b568cca7c946227225a", "居民人均可支配收入累计值", "元", "Q"),
    ("中国居民人均消费支出累计", "71e8c15775d242b8b212edb4cab6e808", "8e8fb36d72e544658caebd7419900d2a", "居民人均消费支出累计值", "元", "Q"),
    ("中国工业产能利用率", "56a7def4ab0749d8800eab2415f90b54", "57ae79552303418087eee8f4f35b4368", "工业产能利用率当季值", "%", "Q"),
    ("中国实际GDP当季同比", "f9b694c9b79e4ce5958bc88c6410fa67", "170e7f00f8c24ede863c0526b42ae81f", "国内生产总值指数", "%", "Q"),
    ("中国PPI同比", "60e8b361f11c4a878c652a6487a25561", "150633e52b9a470a9a9fd1b296dd6c5b", "工业生产者出厂价格指数", "%", "M"),
    ("中国PPI环比", "677cfbb4f06941af8c1761c4804e58cf", "e64079bae9064aebad1c4c5fe0c8a6ef", "工业生产者出厂价格指数", "%", "M"),
    ("中国CPI同比", "809d2522b0fe4be89142650341b19083", "4ae9047687934a6390984c21d6ddab96", "居民消费价格指数", "%", "old"),
    ("中国CPI同比", "5c7452825c7c4dcba391db5ca7f335c5", "53180dfb9c14411ba4b762307c85920c", "居民消费价格指数", "%", "new"),
    ("中国核心CPI同比", "809d2522b0fe4be89142650341b19083", "c2050e97c49a4763a6d0f0f38bf0b4ed", "不包括食品和能源", "%", "old"),
    ("中国核心CPI同比", "5c7452825c7c4dcba391db5ca7f335c5", "71be3d43d2fb44188199840272463ae0", "不包括食品和能源", "%", "new"),
    ("中国CPI环比", "e6664817f0cd427783cd397770695634", "e437d965279d41ceb9ace591b62f6ffc", "居民消费价格指数", "%", "old"),
    ("中国CPI环比", "b4fad2cf9e0e4af7815b7e9e2e95c5c7", "f3904a1f5a384d54a3944ec6e2df3d1c", "居民消费价格指数", "%", "new"),
]
INTERVALS = {"M": "202101MM-202612MM", "Q": "202101SS-202604SS",
             "old": "202101MM-202512MM", "new": "202601MM-202612MM"}
session = requests.Session()
session.headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


def fetch(cid, indicator, interval):
    payload = {"cid": cid, "indicatorIds": [indicator], "das": [{"text": "全国", "value": "000000000000"}],
               "dts": [INTERVALS[interval]], "showType": "1"}
    for attempt in range(2):
        time.sleep(0.55 + attempt)
        try:
            response = session.post(URL, json=payload, timeout=(6, 14))
            response.raise_for_status()
            return response.json()["data"]
        except (requests.RequestException, ValueError, KeyError):
            if attempt:
                raise


def period_date(label):
    month = re.fullmatch(r"(\d{4})年(\d{1,2})月", label)
    if month:
        return f"{month[1]}-{int(month[2]):02d}-01"
    quarter = re.fullmatch(r"(\d{4})年第?([一二三四1-4])季度", label)
    if quarter:
        number = dict(zip("一二三四", "1234")).get(quarter[2], quarter[2])
        return f"{quarter[1]}-{1 + 3 * (int(number) - 1):02d}-01"
    raise ValueError(f"未知统计期 {label}")


def main():
    frames = {}
    report = []
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for name, cid, indicator, label, unit, interval in SERIES:
        try:
            rows = []
            for row in fetch(cid, indicator, interval):
                for value in row.get("values", ()):
                    raw = value.get("value")
                    if raw in ("", None, "--"):
                        continue
                    original_name = value["i_showname"].strip()
                    if label not in original_name:
                        raise ValueError(f"指标不匹配：{original_name}")
                    number = float(raw)
                    index_based = "=100" in original_name.replace(" ", "")
                    if index_based and unit == "%":
                        number = round(number - 100, 8)
                    marker = row.get("name") or row["code"]
                    rows.append((period_date(marker), number, unit, marker, raw, original_name, cid, indicator,
                                 "https://data.stats.gov.cn/dg/website/page.html", retrieved))
            if not rows:
                raise ValueError("返回空序列")
            frames.setdefault(name, []).extend(rows)
            report.append({"名称": name, "分段": interval, "状态": "成功", "条数": len(rows)})
        except (ValueError, TypeError, KeyError, requests.RequestException) as exc:
            report.append({"名称": name, "分段": interval, "状态": "失败", "原因": str(exc)})
        print(json.dumps(report[-1], ensure_ascii=False), flush=True)
    for name, rows in frames.items():
        frame = pd.DataFrame(rows, columns=["日期", "值", "单位", "统计期", "来源原值", "来源原名", "目录编码",
                                            "指标编码", "来源", "采集时间UTC"]).sort_values("日期")
        if frame["日期"].duplicated().any():
            raise ValueError(f"{name}存在重复统计期")
        if name == "中国城镇调查失业率":
            latest = "2026-11-01"
            if latest not in set(frame["日期"]):
                frame.loc[len(frame)] = [latest, 5.1, "%", "2026年11月", "5.1", "全国城镇调查失业率",
                                         "", "", "https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966084.html", retrieved]
        frame.to_csv(ROOT / "历史数据" / f"{name}_国家统计局.csv", encoding="utf-8-sig", index=False)
    (ROOT / "国家统计局补采记录.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
