"""Track-aware evidence cards: find real local paragraphs, never treat a missing source as support."""
from pathlib import Path
from functools import lru_cache
import hashlib, json, re, csv
from c_knowledge.kb_paths import REVIEW_MANIFEST, knowledge_root
from c_knowledge.review_textbooks import review_catalog, review_textbook_cards

EVENTS={'Q011':'个人消费贷款贴息','Q012':'超长期特别国债','Q021':'GDP数据的初步核算与最终核实','Q027':'商业银行存款利率下调','Q028':'地方政府隐性债务置换一揽子方案','Q046':'金价上涨','Q090':'设备更新和消费品以旧换新','Q098':'中小微企业贷款贴息','Q099':'服务业经营主体贷款贴息','Q100':'居民购房贷款贴息政策'}
CHECKED=REVIEW_MANIFEST
EVENTS["Q041"] = "国家育儿补贴制度"
GEN={'professional':'说明你会依据哪些可核查的数据做决定，并写明一个足以改变结论的现实约束。','academic':'明确机制、必要假设和可证伪的预测，解释何时不能得到同一结论。'}
def _root():
    return knowledge_root()
def _text(p):
    return _text_cached(str(p),p.stat().st_mtime_ns,p.stat().st_size)
@lru_cache(maxsize=36)
def _text_cached(path,mtime,size):
    return Path(path).read_text('utf-8-sig')
def _records(k,event):
    records=json.loads(_text(CHECKED))
    out=[]; gaps=[]
    for row in records:
        if row['event']!=event: continue
        rel=Path(row['path'])
        f=(k/Path(*rel.parts[1:])).resolve()
        try:
            if not f.is_relative_to(k): raise ValueError()
            text=_text(f)
            section=re.search(r'^###\s+'+re.escape(row['locator'])+r'\s*\n(.*?)(?=^#{2,3}\s|\Z)',text,re.S|re.M)
            if not section or hashlib.sha256(section[1].strip().encode()).hexdigest()!=row['sha256']:
                raise ValueError()
            out.append({key:value for key,value in row.items() if key not in ('sha256','archive_url')})
        except (OSError,ValueError):
            gaps.append(row['title']+' '+row['locator']+'：本机原段缺失或版本不同，未作为依据。')
    return out,gaps
def _book(k,folder,name,ref,snippet,claim,limit,ident,verification):
    f=k/'01-教材知识库'/'教材转录'/folder/name
    if not f.is_file() or not f.resolve().is_relative_to(k): return None
    digest, start, size = snippet
    verification_line = next((line.strip() for line in _text(f).splitlines()
                             if hashlib.sha256(line.strip().encode()).hexdigest() == digest), None)
    if verification_line is None: return None
    snippet = verification_line[start:start + size]
    return dict(kind='textbook',id=ident,title=('宏观经济学' if '曼昆' in folder else name.replace('.md','')),locator=ref,path='c_knowledge/'+f.relative_to(k).as_posix(),url='',claim=claim,excerpt=snippet,limitation=limit,verification=verification)
def _q084(k):
    hist=k/'02-指标与数据'/'历史数据'
    val=hist/'贵州茅台估值_AKShare.csv'; reports=hist/'贵州茅台年度三表与派生指标.csv'; ev=hist/'贵州茅台简化EV_EBITDA.csv'
    def match(file,key,val):
        return next((n,row) for n,row in enumerate(csv.DictReader(_text(file).splitlines()),2) if row[key]==val)
    i,t=match(val,'数据日期','2024-12-31');j,a=match(reports,'报告期','2024-12-31');h,e=match(ev,'报告期','2024-12-31')
    implied=float(t['总市值'])/float(t['PE(静)'])/1e8; earnings=float(a['PARENT_NETPROFIT'])/1e8
    if abs(implied-earnings)>0.005: raise ValueError('供应商数据已变')
    cards=[]
    for file,num,ex,claim,boundary in [(val,i,'PE(TTM)='+t['PE(TTM)']+'；PE(静)='+t['PE(静)'],'2024年末总市值除以静态PE，反推所用净利润约%.2f亿元。'%implied,'仅核对该供应商CSV，不能推定这是交易日已知利润。'),(reports,j,'归母净利润%.2f亿元；披露日%s'%(earnings,a['maotai_profit_披露日'][:10]),'反推分母对应下一年4月才披露的年报；回测须改用当时已经披露的滚动收益。','当期末静态PE与TTM不能简单混用，不代表低估。'),(ev,h,'估值交易日='+e['估值交易日'],'EV/EBITDA采用年报披露后交易日，不与题中年末PE同日。','两个比率分子、分母均不同，没有必然大小关系。')]:
        cards.append(dict(id='Q084:'+file.stem,kind='data',title=file.stem,locator='CSV 第%d行（含表头）'%num,path='c_knowledge/'+file.relative_to(k).as_posix(),url='',claim=claim,excerpt=ex,limitation=boundary,verification='local_data_checked'))
    return cards
def get_track_evidence(question_id,interview_track):
    if interview_track not in GEN: raise ValueError('interview_track 只支持 professional 或 academic')
    track=interview_track; q=str(question_id).strip().upper(); k=_root()
    evt=EVENTS.get(q); news=[]; books=[]; gaps=[]
    result=dict(interview_track=track,sources=[],source_gaps=gaps,improvement_task=GEN[track])
    if evt:
        try: news, missing=_records(k,evt);gaps.extend(missing)
        except (OSError,KeyError,ValueError,TypeError):
            gaps.append('已核资料目录不可读，本次不引用新闻。')
        if not news:gaps.append('当前没有可回查的已核新闻段落；不要把待核新闻当成事实。')
    if q in review_catalog():
        books, missing = review_textbook_cards(k, q)
        gaps.extend(missing)
    elif q=='Q041':
        gaps.append('实施方案可核对资格、发放和财政分担。判断生育、消费和财政净影响需要后续数据及可信对照。')
    elif q=='Q098':
        if track=='professional':
            b=_book(k,'五本金融核心教材','公司理财.md','罗斯等《公司理财》第9版，第6章§6.1，书页111／PDF第124页，转录锚点pdf-0124',('4724c0dd87a2e4cc73a5918282936ac3757be64dad139681e4b7832e165a96b9', 33, 17),'比较扩产与不扩产的增量现金流，纳入初始投入、需求和资金约束，按适当贴现率评价净现值。','这说明如何决策，不证明企业已实际扩产，也不能用贷款利率直接替代全项目贴现率。','Q098:ross9:pdf-0124','original_pdf_checked')
            result['improvement_task']='列出扩产与不扩产的增量现金流，分别在销量低于预期和贴息到期时重算NPV；说明哪一项会改变决定。'
        else:
            b=_book(k,'原有三本教材/宏观经济学_曼昆','第17章_投资理论.md','曼昆《宏观经济学》第9版，第17章§17.1，书页389–390／PDF第409–410页',('ca6bb62818ba8d036a0523241e7405b5a426ec6bd66ed7173728eee1d5e3ad4f', 88, 26),'在其他条件不变且贴息确实降低新增资本用资成本时，资本边际产量超过成本的项目范围可扩大。','由理论推到投资增长还需需求预期、资本品价格等条件；原页定位来自教材转录，不用OCR还原公式。','Q098:mankiw9:pdf-0410','local_transcript_checked')
            result['improvement_task']='画出资本边际收益和使用成本，说明贴息何时会让边际项目越过投资门槛；设计不受同期冲击混淆的对照。'
        if b:books.append(b)
        else:gaps.append('指定方向教材章节或关键段落缺失，本次不引用。')
        gaps.extend(['政策文件界定安排；并未给出1.5与1这两个具体数值的因果论证，解释其动机应标为推断。','实际投资和就业效果仍缺企业层面的资格、获贷与贴息到账记录、投资或就业结果、可比对照及同期冲击信息。教材只解释机制。','除已列明回查段落，其他媒体报道和快照不作已核依据。'])
        news.sort(key=lambda x:['1:5','1:7','2:5','2:10','2:14','1:6','2:8'].index(x['locator']) if x['locator'] in ['1:5','1:7','2:5','2:10','2:14','1:6','2:8'] else 99)
    elif q=='Q001':
        b=_book(k,'原有三本教材/宏观经济学_曼昆','第12章_总需求Ⅱ：应用IS—LM模型.md','曼昆《宏观经济学》第9版，第12章§12.1、图12-1，书页259–260／PDF第279–280页',('333362981e736ec8a3fa68a1e3e0a0782d44e1f2f1713746c388cf704c2cc103', 9, 20),'在短期封闭经济、价格和实际货币供给固定、常规斜率下，政府购买使IS右移，均衡产出和利率上升，私人投资受挤出。','固定利率目标、LM近水平或投资对利率不敏感时结论会变化；原页定位已对转录，非实证证明。','Q001:mankiw9:pdf-0280','local_transcript_checked')
        if b:books.append(b)
        else:gaps.append('未找到第12章对应原段。')
        result['improvement_task']='用一个现实的货币政策约束说明挤出会怎样变化。' if track=='professional' else '画出IS右移前后的均衡，分别讨论LM水平与投资不敏感两种边界。'
    elif q=='Q084':
        try: books.extend(_q084(k))
        except (OSError,StopIteration,KeyError,ValueError,ZeroDivisionError) :gaps.append('估值CSV或年报口径未能复算，本次不引用。')
        gaps.append('未取得该供应商历史点时分母的完整修订记录；如需时点回测应重建公告可用集。')
    elif evt:
        from c_knowledge.retrieve import retrieve as _retrieve
        try:
            t=_retrieve(evt,interview_track=track,limit=3)
            for hit in t.get('hits',[]):
                s=hit.get('source',{})
                if s.get('type')!='textbook':continue
                lp=s['locator'];pg=s.get('pdf_pages')
                if pg:lp+=' / PDF '+'–'.join(map(str,dict.fromkeys(pg)))
                books.append(dict(kind='textbook',id=hit['id'],title=s['title'],locator=lp,path=s['path'],url='',excerpt=hit['text'][:72],claim=hit['supports'],limitation='教材转录只说明一般理论或做法，不能证明该事件的实际效果。',verification='local_transcript_checked'))
                break
            if not books:gaps.append('未定位到对应方向的教材片段。')
        except (OSError,ValueError,KeyError,ImportError):gaps.append('教材索引不可用，暂不引用。')
        gaps.append('只核所列段落；同主题其他候选没有逐篇复核。政策发布或市场统计不等于因果效果。')
    else:
        gaps.append('该题未额外绑定已核的双方向专题卡；可另查通用教材，不能据此确认具体事件或实证效果。')
    result['sources']=books+news
    return result

if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser(description='离线复跑双方向证据检索');a.add_argument('question_id');a.add_argument('track',choices=tuple(GEN))
    args=a.parse_args();print(json.dumps(get_track_evidence(args.question_id,args.track),ensure_ascii=False,indent=2))
