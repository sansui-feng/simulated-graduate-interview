"""Public, local-only finance-video recommendation restricted to C whitelist."""
from urllib.parse import urlsplit
import re

PLATFORMS={"bilibili":("www.bilibili.com","bilibili.com"),
           "douyin":("www.douyin.com","douyin.com","jingxuan.douyin.com")}
EMPTY={"status":"search_incomplete","stage":"finance_whitelist","material":None}

def _safe_url(value,platform):
    try:
        u=urlsplit(value)
        if u.scheme!="https" or u.hostname not in PLATFORMS.get(platform,()) or u.username or u.password or u.port not in (None,443):
            return None
        return u
    except (ValueError,TypeError):
        return None

def _public_material(item,match_level="topic"):
    if not isinstance(item,dict) or match_level!="topic":return None
    if item.get("verification")!="public_finance_metadata" or item.get("category")!="finance_case" or item.get("match_level")!=match_level:return None
    platform=item.get("platform")
    if platform not in ("bilibili","douyin") or item.get("kind")!="video" or item.get("type")!=platform:return None
    # C owns the explicit author-account allowlist; names alone are not proof.
    from c_knowledge.finance_case_supplement import is_whitelisted_material
    if not is_whitelisted_material(item):return None
    url=item.get("url")
    u=_safe_url(url,platform)
    if u is None:return None
    if platform=="bilibili" and not re.fullmatch(r"/video/(BV[0-9A-Za-z]{10}|av[0-9]+)/?",u.path):return None
    if platform=="douyin" and (u.hostname=="v.douyin.com" or not re.fullmatch(r"/(?:m/)?video/[0-9]+/?",u.path)):return None
    fields=("title","author","author_id","source_id","video_id","url","locator","note","scope","published_on","metadata_checked_on","checked_on")
    out={k:item[k].strip()[:600] for k in fields if isinstance(item.get(k),str)}
    if not out.get("title") or not out.get("url") or not out.get("locator") or not out.get("scope"):return None
    out.update(type=platform,platform=platform,kind="video",category="finance_case",verification="public_finance_metadata",match_level=match_level,playback=None)
    # Never trust an arbitrary iframe URL. Only expose a matching official video ID and numeric position.
    if platform=="bilibili":
        p=item.get("playback")
        m=re.fullmatch(r"/video/(BV[0-9A-Za-z]{10}|av[0-9]+)/?",u.path)
        if isinstance(p,dict) and m:
            part=p.get("part");t=p.get("start_seconds")
            if type(part) is int and 1<=part<=10000 and type(t) is int and 0<=t<=86400:
                ident=m[1]
                if ident.startswith("BV") and p.get("bvid")==ident:
                    out["playback"]={"bvid":ident,"part":part,"start_seconds":t}
                elif ident.startswith("av") and type(p.get("aid")) is int and p["aid"]==int(ident[2:]):
                    out["playback"]={"aid":p["aid"],"part":part,"start_seconds":t}
    return out

def public_recommendation(question):
    """Only the new C finance-video whitelist. Never consult former teaching or article catalogs."""
    try:
        from c_knowledge.finance_case_supplement import recommend_finance_case
        data=recommend_finance_case(question)
        if not isinstance(data,dict):return dict(EMPTY)
        if data.get("status")=="no_match":
            return {"status":"no_match","stage":"finance_whitelist","material":None}
        if data.get("status")!="recommended":return dict(EMPTY)
        level=data.get("match_level")
        if level!="topic":return {"status":"no_match","stage":"finance_whitelist","material":None}
        material=_public_material(data.get("material"),level)
        return {"status":"recommended","stage":"finance_whitelist","match_level":level,"material":material} if material else dict(EMPTY)
    except Exception:
        return dict(EMPTY)
