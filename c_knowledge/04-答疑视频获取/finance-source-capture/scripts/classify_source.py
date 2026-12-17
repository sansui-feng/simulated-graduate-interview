"""Label source provenance without changing the archived content."""

import argparse
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


AUTHORITY_SITES = ("mof.gov.cn", "pbc.gov.cn", "nfra.gov.cn", "ndrc.gov.cn")
AUTHORITY_ACCOUNTS = {"财政部", "中国人民银行", "国家金融监督管理总局"}
FORMAL_DOCUMENT = re.compile(r"(?:通知|公告|通报|决定|实施方案|办法|规定)$|^.+公告〔\d{4}〕第\d+号$")
DOCUMENT_NUMBER = re.compile(r"[\u4e00-\u9fff]{1,10}〔\d{4}〕(?:第)?\s*\d+\s*号")
REPRINT = re.compile(r"(?:本文)?(?:转载自|转自|转引自|原文刊载于|稿源[：:])\s*([^，。；\n]{2,25})")
OUTLET_LEAD = re.compile(
    r"(央视网|央视新闻客户端|新华社|新华网|人民日报|人民网|中国新闻网|中新社|央广网|国际在线)"
    r"\s*(?:消息|(?:[\u4e00-\u9fff]{1,8}\s*\d{1,2}月\d{1,2}日)?电)(?=[\s（(：:]|$)"
)
OUTLET_HOSTS = {"央视网": ("cctv.com",), "新华社": ("news.cn", "xinhuanet.com"),
                "人民日报": ("people.com.cn",), "人民网": ("people.com.cn",),
                "中国新闻网": ("chinanews.com.cn",), "中新社": ("chinanews.com.cn",),
                "央广网": ("cnr.cn",), "国际在线": ("cri.cn",)}
FIRSTHAND = re.compile(r"(?:本报记者|本台记者|本网记者).{0,40}(?:采访|现场|调查|走访|获悉)")
EXPLAINER = re.compile(r"一图读懂|深度解读|政策解读|知识科普|新闻盘点|要闻汇总|新闻综述|财经解说|二次剪辑|图解[：:】]")
COMMENTARY = re.compile(r"帮大家捋一捋|今天.{0,12}给你.{0,6}讲解|(?:本视频|本文)(?:主要)?(?:解读|复盘|汇总)")


def field(name, text, paragraph=None):
    basis = {"field": name, "match": text}
    if paragraph is not None:
        basis["paragraph"] = paragraph
    return basis


def label(category, detail, basis):
    top = {"original": "原始新闻", "processed": "加工内容", "unknown": "待核"}[category]
    return {"category": category, "tags": [top, detail] if detail else [top], "basis": basis}


def normalize_publisher(name):
    name = re.sub(r"\s+", "", name or "")
    aliases = {"央视新闻客户端": "央视新闻", "新华网": "新华社"}
    return aliases.get(name, name)


def has_domain(host, sites):
    return any(host == site or host.endswith("." + site) for site in sites)


def classify(record):
    title = (record.get("title") or "").strip()
    description = record.get("description") or ""
    publisher = record.get("publisher") or record.get("uploader") or ""
    origin = record.get("origin") or ""
    host = urlsplit(record.get("url") or record.get("source_url") or "").hostname or ""
    route = record.get("route") or ""
    opening = [
        (number, block["text"][:420])
        for number, block in enumerate((record.get("blocks") or [])[:4], 1)
        if block.get("text")
    ]

    if origin and publisher and normalize_publisher(origin) != normalize_publisher(publisher):
        return label("processed", "转载或转述", [field("publisher", publisher), field("origin", origin)])
    outlet_credit = None
    for number, text in opening:
        match = REPRINT.search(text)
        if match:
            return label("processed", "转载或转述", [field("body", match[0], number)])
        match = OUTLET_LEAD.search(text)
        if match:
            outlet = normalize_publisher(match[1])
            if not (outlet == normalize_publisher(publisher) or has_domain(host, OUTLET_HOSTS.get(outlet, ()))):
                return label("processed", "转载或转述", [field("body", match[0], number)])
            outlet_credit = field("body", match[0], number)
    match = EXPLAINER.search(title) or COMMENTARY.search(description)
    if match:
        source_field = "title" if match.re is EXPLAINER else "description"
        return label("processed", "解读或整理", [field(source_field, match[0])])

    if route == "provided-text" or route.startswith("provided-html"):
        return label("unknown", None, [field("route", "正文或摘录由用户提供，原始发布关系待核")])

    formal = FORMAL_DOCUMENT.search(re.sub(r"[（(][^）)]{1,50}[）)]$", "", title))
    authority_site = has_domain(host, AUTHORITY_SITES)
    authority_account = (host == "mp.weixin.qq.com" and route.endswith("+wechat")
                         and publisher in AUTHORITY_ACCOUNTS and title.startswith(publisher))
    if formal and (authority_site or authority_account):
        basis = [field("publisher" if authority_account else "source_host",
                       publisher if authority_account else host), field("title", formal[0])]
        for number, text in opening:
            match = DOCUMENT_NUMBER.search(text)
            if match:
                basis.append(field("body", match[0], number))
                break
        if len(basis) == 2 and route.endswith("+ndrc") and has_domain(host, ("ndrc.gov.cn",)):
            match = DOCUMENT_NUMBER.search(title)
            if match:
                basis.append(field("title", match[0]))
        if len(basis) == 3 or authority_account:
            return label("original", "官方原文", basis)

    for number, text in opening:
        match = FIRSTHAND.search(text)
        if match and publisher and host and len(publisher) > 1 and "." not in publisher:
            return label("original", "第一手报道", [field("publisher", publisher), field("body", match[0], number)])
    if outlet_credit and host and publisher:
        return label("original", "第一手报道", [field("publisher", publisher), outlet_credit])
    return label("unknown", None, [field("provenance", "缺少能判定首发、转述或解读的依据")])


def main():
    cli = argparse.ArgumentParser(description="为已采集的视频或新闻元数据判断来源类型。")
    cli.add_argument("metadata", type=Path)
    cli.add_argument("--write", action="store_true", help="把标签保存进元数据")
    args = cli.parse_args()
    record = json.loads(args.metadata.read_text(encoding="utf-8"))
    result = classify(record)
    if args.write:
        record["classification"] = result
        with NamedTemporaryFile(dir=args.metadata.parent, suffix=".tmp", mode="w",
                                encoding="utf-8", delete=False) as output:
            output.write(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        staging = Path(output.name)
        try:
            staging.replace(args.metadata)
        finally:
            staging.unlink(missing_ok=True)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
