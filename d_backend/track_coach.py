"""Direction-specific coaching, used by both offline and API practice.

Offline deterministic prompts are teaching rules, not a semantic grading model.
No network calls; evidence is provided separately by the C retrieval adapter.
"""
import re

TRACKS = ("professional", "academic")
_CONFIG = {
 "professional": ("专硕", "给出要作出的决策，解释用什么数据比较可选方案、受哪项现实约束。"),
 "academic": ("学硕", "说清机制、必要假设及反例；涉及实证时说明什么观察能区分机制与其他解释。"),
}
# A criterion matches only when one term from every group is present, not just the topic noun.
_PLANS = {
 ("Q011","professional"): [
  ("实际消费信贷成本", (("实付利率","实际利率","实际承担","借贷成本","融资成本","实际付息"),("消费","借款","借贷"),("下降","降低","减少","更低")),
   "站在借款居民的角度，贴息通过哪个中间环节改变其消费决策？",
   "区分贷款合同利率和居民实付利息，再解释消费决策如何变化。"),
  ("经办条件与约束", (("用途","收入预期","消费意愿","银行风险","授信","还款能力","挪用","套利"),("核对","审核","如果","若","下降","不足","未必","不一定","防止","识别")),
   "如果居民收入预期下降，你会如何判断贴息后是否仍值得增加借款消费？",
   "明确还款能力、真实消费需求或贷款用途等约束，再作贷款决策。"),
  ("真实新增消费", (("新增消费","提前消费","替代消费","消费支出","消费贷"),("对照","比较","基准","反事实","政策前后","原本")),
   "你会核对哪项数据来区分贴息带来的新增消费与原本就会发生的消费？",
   "选择实际消费支出或消费贷数据，并说明可比基准。")],
 ("Q011","academic"): [
  ("成本到消费的机制", (("实付利率","实际利率","实际承担","借贷成本","融资成本","实际付息"),("消费","借款","借贷"),("下降","降低","减少","更低")),
   "在合同利率不变时，财政贴息如何通过居民的借贷选择传导至消费？",
   "写出财政补差、借款人实际信贷价格和消费选择之间的传导链。"),
  ("机制成立条件", (("收入预期","消费意愿","借贷意愿","利率敏感","信贷约束","信贷供给","还款能力"),("如果","若","即使","未必","不一定","下降","不足","只有","条件")),
   "如果居民收入预期同时下降，原来的消费增长预测在什么条件下可能失效？",
   "区分融资价格效应与收入预期、信贷约束，写出必要条件或反例。"),
  ("政策效果识别", (("对照组","反事实","平行趋势","双重差分","因果识别","政策前后","对比"),("消费","贷款")),
   "仅凭住户短期贷款下降，怎样设计一个可信比较来识别贴息对消费的净效应？",
   "区分短期住户贷款与消费贷口径，明确比较组、结果变量和识别条件。")],
 ("Q098","professional"): [
  ("扩产依据", (("净现值","npv","增量现金流","投资收益","预期回报","预期收益"),("大于","高于","为正","比较","覆盖","超过","仍为负","为负","小于","低于","不足")),
   "假设你是这家中小微企业的财务负责人，拿到贴息后，依据什么决定这条生产线该不该扩产？",
   "把“利息更低”改写成一个扩产标准：用增量现金流估计项目价值，说明什么情况下仍应放弃。"),
  ("经营约束", (("订单","需求","授信","产能利用率","现金流","资金链"),("如果","若","即使","不足","下降","减少","下滑","收紧","不确定")),
   "如果贴息额度不变，但新订单少于预期，你会如何调整扩产决定？",
   "在原判断后补一条停止条件，例如订单不足时，哪一项预测会改变你的决策。"),
  ("实际效果", (("实际投资","资本开支","设备订单","已购设备","固定资产投资"),("比较","对照","基线","反事实","对比")),
   "你会用哪项实际经营记录来检验企业是否真的新增了投资，而不是仅换了一笔便宜贷款？",
   "写出一项实际投资记录和一个可比基准，把资金更便宜与企业已扩产区分开。")],
 ("Q098","academic"): [
  ("融资成本与投资门槛", (("融资成本","使用成本","资本成本","资金成本","实际利率"),("投资门槛","边际产出","边际回报","边际收益","临界","原本不可行","原来不可行")),
   "保持预期需求不变，融资成本下降是怎样改变企业接受新增投资项目的门槛的？",
   "把融资成本变化接到资本使用成本，再比较边际项目的预期回报与门槛。"),
  ("理论边界", (("融资约束","需求","预期回报","不确定性","信贷配给","沉没成本"),("如果","即使","未必","不一定","仍","不足","下降","只有","条件")),
   "如果企业对未来销量的预期同时变差，融资成本下降还能推出投资一定增加吗？",
   "指出推导里保持不变的一项条件，再构造条件不满足时投资不增加的情况。"),
  ("因果识别", (("对照组","反事实","平行趋势","识别策略","断点"),("投资","资本开支","设备")),
   "政策出台后投资上升，你会选什么对照来排除同期需求回暖这一解释？",
   "区分机制预测与已识别的政策效应，说明比较对象、可检验假设和所需投资数据。")],
 ("Q001","professional"): [
  ("企业决策中的挤出", (("利率","融资成本"),("投资","项目","净现值","回报率"),("高于","超过","上升","推迟","放弃","为负")),
   "如果你负责一个需要借款的项目，在题设财政扩张后，你会依据什么决定是否暂缓投资？",
   "把市场利率接到项目融资或折现成本，再交代哪些边际项目可能不再可行。"),
  ("决策边界", (("利率不变","盯住利率","固定利率","利率不敏感","对利率不敏感"),),
   "如果这个项目已锁定借款利率，哪条理由还支持暂缓投资？", "说明企业面对的实际资金成本是否改变，不要直接把市场均衡照搬到单个项目。")],
 ("Q001","academic"): [
  ("货币市场均衡", (("货币需求","交易需求","交易性"),("利率","资金价格"),("收入","产出")),
   "政府购买增加之后，货币市场哪个环节使均衡利率改变？",
   "从 IS 右移后产出增加出发，说明货币需求、给定的实际货币供给与均衡利率。"),
  ("挤出的边界", (("盯住利率","维持利率","固定利率","水平","利率不敏感","对利率不敏感"),),
   "只把央行的条件改成维持利率不变，私人投资还会按原来的机制被挤出吗？",
   "只改动一个假设，比较原均衡和新均衡下利率、私人投资的变化。")],
}

# (conditional-match phrase, what to clarify, action). Restrict to strong, unqualified statements.
_ERRORS = {
 "Q011":[
 (r"(?:财政)?贴息(?:政策)?(?:本质上)?(?:就?是|就?等于|等同于)(?:央行)?降息|(?:央行)?降息(?:就?是|就?等于)(?:财政)?贴息",
  "这笔贴息究竟是谁承担，改变的是居民实际付息还是央行政策利率？",
  "区分财政补差、借款人的实际付息与货币政策利率。"),
 (r"(?:所有|全部)(?:住户)?短期贷款(?:都|均)?(?:是|等于|属于)消费贷|住户短期贷款(?:就?是|就?等于)消费贷",
  "住户短期贷款的统计口径中还可能包含哪类非消费用途的贷款？",
  "说明住户短期贷款与消费贷款的统计范围并不相同。")],
 "Q098":[
 (r"(?:贷款)?贴息(?:政策)?(?:本质上)?(?:就?是|就?等于|等同于|相当于)(?:央行)?(?:降息|再贷款)|(?:央行)?降息(?:就?是|就?等于)(?:贷款)?贴息",
  "这笔贴息究竟是谁出钱，改变的是企业实付利息还是央行政策利率？",
  "分开说明财政贴息的支付方、适用贷款，以及央行降息改变的利率。"),
 (r"(?:贴息|贴息政策).{0,5}(?:惠及|适用(?:于)?|覆盖)(?:所有|全部)(?:企业|贷款)|(?:所有|每家)(?:企业|公司)(?:都|均)(?:能|可以|会)(?:拿到|享受|获得)(?:贷款)?贴息",
  "材料限定了哪些企业和贷款可以享受贴息？", "核对文件里的企业性质和贷款用途，不能把条件性支持说成普惠所有企业。"),
 (r"(?:有(?:了)?贴息|获(?:得)?(?:贷款)?贴息|融资成本(?:下降|降低)|贷款利率下降).{0,6}(?:一定|必然|必定)(?:会)?(?:扩产|增加投资|带来投资增长)|(?:投资|扩产)(?:一定|必然)(?:会)?(?:增加|增长)",
  "如果项目预期回报仍不足以覆盖投入，降低利息还足以推出投资增加吗？", "把政策安排、可能的机制和已观察到的投资效果分别说清。")],
 "Q001":[
 (r"(?:增加政府购买|政府购买(?:增加|上升)|扩张性财政政策|财政扩张).{0,7}(?:(?:使|令)?lm(?:曲线)?(?:直接)?(?:右移|左移|下移)|(?:使|令)?is(?:曲线)?(?:直接)?左移)|政府购买(?:增加|上升).{0,5}(?:是)?沿(?:着)?is(?:曲线)?移动",
  "在题设货币供给未变时，政府增加购买首先改变哪个市场的均衡条件？", "先辨别是 IS 本身移动还是沿 LM 移动，再说利率如何反应。"),
 (r"(?:财政扩张|增加政府购买)(?:总是|必然|一定)(?:会)?(?:完全)?挤出",
  "若央行保持利率不变，原来的挤出推论还成立吗？","写出私人投资被挤出的一个必要传导环节及一个例外。")],
 "Q077":[(r"(?:两个)?互斥项目.{0,6}(?:一定|应该|总是|就要)选(?:择)?irr(?:较|更)?高","互斥项目中，更高的 IRR 能说明多创造了多少项目价值吗？","在共同资本成本下比较增量净现值，避免按 IRR 单独排序。")],
}
# Explicit assertions only. Retain clause boundaries so a trailing rejection or a
# reporting verb before a colon applies to its claim, rather than to the whole answer.
_QUOTES = re.compile(r"""“[^”]*”|「[^」]*」|『[^』]*』|‘[^’]*’|"[^"]*"|'[^']*'""")
_PARTS = re.compile(r"([^，,：:。.；;！？!?\n]+)([，,：:。.；;！？!?\n]*)")
_STANCE = re.compile(
    r"不(?:认为|觉得|同意|认同|认可|支持|赞成|相信|确定|清楚)|反对|拒绝承认|否认|不能(?:断定|认为|说)|"
    r"不敢(?:断定|说)|不代表我|不知(?:道|是否)|怀疑|质疑|误以为|错以为|误认为|"
    r"需要纠正|常见误解|错误答案|站不住脚|(?:(?:有|别)人|有同学|同学|老师|题目|他人)(?:曾|可能|也|会)?(?:说|认为|问|主张)|"
    r"我(?:原本|原来|之前|曾经)(?:以为|认为)|是否|能否|会不会|是不是|为什么说|到底|还是|难道|[吗么]$"
)
_LEAD_IN = re.compile(r"(?:不(?:认为|认同|同意)|不能(?:说|认为)|错误(?:观点|说法)(?:是)?|有人(?:说|认为|问)|(?:同学|老师|题目)(?:说|问)|(?:比如|例如)有人说)$")
_REJECTS_PREVIOUS = re.compile(
    r"^(?:但)?(?:其实|显然)?(?:我(?:认为|觉得))?(?:(?:这|那|该|前述|上述)(?:一项|一|个|种)?(?:说法|判断|观点|结论|表述|理解|推断|句话|点)?)?"
    r"(?:显然|肯定|其实|我认为)?(?:并|也)?(?:是)?(?:错(?:误)?|不(?:对|正确|成立|认同|同意|认可|确定)|有误|说反了|不能成立|值得商榷|站不住脚|我反对|我不同意|并非如此)"
)
_REJECTS_OWN = re.compile(r"(?:说法|观点|结论|表述|判断)?(?:显然)?(?:并)?(?:是)?(?:错(?:误的?|的|了)|不对|不成立|不正确|有误)[的]?$")
_QUERY_PREVIOUS = re.compile(r"^(?:(?:这|这种|这个)(?:说法|判断|结论)?|你觉得|请问)?(?:是吗|对吗|对不对|正确吗|成立吗|是否(?:正确|成立))$")
_CONDITIONAL = re.compile(r"^(?:假如|假设|如果|倘若|若是|若)")
_GUARD = re.compile(r"不等于|不意味|不能|不可能|不一定|不必然|并非|不是|并不|未必|否定|不应|错误(?:是|地)|误以为|错把|以为|所谓|别把|不要|并未|不(?:会|能|该|使|令|导致)|没有|没(?:有)?使")

def _normalize(s): return re.sub(r"[\s，,：:、“”「」\"‘’]", "", str(s or "")).lower()
def _match(txt, groups):
    from .track_guides import keyword_present
    return all(any(keyword_present(word,txt) for word in group) for group in groups)

def _claim_clauses(answer):
    """Yield conservative evidence of a student's own position, not quoted alternatives."""
    raw = _QUOTES.sub("〈引文〉", str(answer or ""))
    raw = re.sub(r"而是|但是|不过|然而", "；", raw)
    parts = [(_normalize(m[1]), m[2]) for m in _PARTS.finditer(raw)]
    for i, (clause, end) in enumerate(parts):
        if (not clause or "〈引文〉" in clause or _STANCE.search(clause)
                or _REJECTS_OWN.search(clause) or _CONDITIONAL.match(clause) or re.search(r"[?？]", end)):
            continue
        if i:
            before, sep = parts[i - 1]
            if re.search(r"[,，:：]", sep) and (_LEAD_IN.search(before) or _CONDITIONAL.match(before)):
                continue
        if i + 1 < len(parts):
            after = parts[i + 1][0]
            if _REJECTS_PREVIOUS.match(after) or _QUERY_PREVIOUS.match(after):
                continue
        yield clause

def _error(qid, s):
    patterns = _ERRORS.get(qid)
    if not patterns:
        return None
    for clause in _claim_clauses(s):
        if _GUARD.search(clause):
            continue
        for pat, question, task in patterns:
            if re.search(pat, clause):
                return (question, task)
    return None

def _is_shift_correction(answer):
    claims = [c for c in _claim_clauses(answer) if not _GUARD.search(c)
              and not re.search(r"猜测|也许|或许|可能是", c)]
    # Mentioning the right curve inside a question, denial, or after a
    # contradictory assertion is not sufficient evidence of a corrected answer.
    return (any(re.search(r"is(?:曲线)?(?:右移|向右移(?:动)?)", c) for c in claims)
            and not any(re.search(r"(?:lm(?:曲线)?(?:也|同时|会){0,2}(?:右移|左移|下移|向右移动|向左移动)|is(?:曲线)?(?:也|同时|会){0,2}(?:左移|向左移动))", c)
                        for c in claims))

def model_track_instruction(interview_track, question_id):
    track = str(interview_track or "").lower()
    if track not in TRACKS: raise ValueError("interview_track 仅支持 professional / academic")
    label, guidance=_CONFIG[track]
    special = (" Q098 须区分财政贴息、理论机制与实际投资效果；对真实结果不能从单份政策或教材直接推断。"
               if str(question_id).upper()=="Q098" else "")
    return (f"本场方向为{label}。{guidance} 两方向都先澄清明确概念错误或证据越界，再选择一个方向追问。"
            "辨别否定、条件和转述，不把准确限定判错。每轮只问一个问题。重答后明确新增与尚缺内容，"
            "给一项可执行改进任务，已补齐则给迁移任务；只能引用实际命中的来源。"+special)

def _default_plan(track, q):
    typ=(q or {}).get("type","") if isinstance(q,dict) else ""
    topic=str((q or {}).get("topic","")).split(">")[-1].strip() if isinstance(q,dict) else ""
    anchor=("围绕“"+topic[:60]+"”，") if topic else ""
    pc={"概念辨析":("实际判断标准","实际使用时，你会观察什么来区分这两种情况？"),
        "经典模型":("模型用于判断","只选一个题中变量，它变动到什么情形会让你改变决策？"),
        "数据判断":("比较数据口径","如果要据此行动，你会先核对哪个数据口径以免下错判断？"),
        "财经材料":("材料支持的决策","从材料里挑一条你会据以行动的证据，为什么选它？")}
    ac={"概念辨析":("概念边界","举出一个两种概念给出不同预测的边界情形，可以吗？"),
        "经典模型":("模型成立条件","只放松一个假设，原推导的哪一步可能不再成立？"),
        "数据判断":("可辨别的解释","什么替代解释也能产生同样的数据现象，怎样区分？"),
        "财经材料":("机制与识别","要从这则材料提出一个可检验的机制，你会用什么比较排除另一种解释？")}
    if isinstance(q,dict) and q.get("language")=="en":
        if track=="professional":
            return ("Decision and evidence", "Which observable piece of evidence in this case would change your decision?", "Name one action, the measured indicator behind it, and the condition under which you would reverse it.")
        return ("Mechanism and assumptions", "Which assumption makes your explanation work, and what would break if it failed?", "State the mechanism, identify its necessary assumption, and propose a counterexample or a discriminating observation.")
    if track=="professional":
        focus, follow=pc.get(typ,("决策依据","现实中你会用哪条可观察证据来决定是否行动？"))
        task="说明一项具体行动，写出用于比较方案的可观察指标，以及会令你放弃该行动的条件。"
    else:
        focus, follow=ac.get(typ,("理论机制与边界","换掉哪一项必要假设，原结论可能失效？"))
        task="明确写出一条从假设通向结论的中间机制，并用一个反例说明它的边界。"
    return focus, anchor+follow, task

# Structural signals are intentionally weak hints, never scores or semantic judgments.
_REASON = re.compile(r"因为|由于|导致|从而|因此|通过|机制|传导|\b(?:because|causes?|leads? to|therefore|through|mechanism|implies?)\b", re.I)
_BOUNDARY = re.compile(r"如果|假设|条件|前提|取决于|未必|不一定|反例|约束|\b(?:if|assum(?:e|ing|ption)|unless|depends? on|provided|constraint|counterexample)\b", re.I)
_EVIDENCE = re.compile(r"对照|反事实|样本|数据|指标|口径|比较|\b(?:data|evidence|control group|counterfactual|compare|sample|indicator|benchmark)\b", re.I)


def _guided_probe(track, q, guide, answer, signals):
    """Select a scaffold, authored probe or transfer without judging free text."""
    q=q or {}
    eng=q.get("language")=="en"
    typ=q.get("type", "")
    raw=str(answer or "")
    reason=bool(_REASON.search(raw)); boundary=bool(_BOUNDARY.search(raw)); evidence=bool(_EVIDENCE.search(raw))
    any_signal=any(item["mentioned"] for item in signals)
    all_signals=bool(signals) and all(item["mentioned"] for item in signals)
    topic=str(guide.get("focus") or q.get("topic", "").split(">")[-1]).strip()[:60]
    prefix=("就本题“"+topic+"”，") if topic and not eng else ""
    # A quantitative working can be substantial even without prose connectors.
    calculation=bool(re.search(r"(?:[=≈<>]|≤|≥)\s*[-+]?\d|\d\s*[%％]",raw))
    if not reason and not any_signal and not boundary and not evidence and not calculation:
        # Ask the foundation rather than immediately jumping to an advanced authored follow-up.
        if track=="professional":
            options={"概念辨析":("现实中的区分依据是什么？", "What concrete observation would distinguish the two concepts in this case?"),
                     "经典模型":("你会先依据哪一个变量作出判断？", "Which variable in the model would you use first to make the decision?"),
                     "财经材料":("材料中哪项事实能支持你的初步判断？", "Which fact in the material supports your initial judgment?"),
                     "数据判断":("作出这个判断前应先核对哪项数据口径？", "Which measurement or unit must you check before drawing the conclusion?")}
            focus="决策依据" if not eng else "Decision basis"
        else:
            options={"概念辨析":("两个概念最根本的区别是什么？", "What is the fundamental distinction between the concepts in this question?"),
                     "经典模型":("从题设到结论，最关键的中间推导是什么？", "What is the key intermediate step from the model assumptions to the conclusion?"),
                     "财经材料":("材料中的政策或现象如何通过一个中间环节影响结果？", "What intermediate mechanism links the policy or event in the material to its outcome?"),
                     "数据判断":("从题给数据到这个结论，需要哪项关键推理？", "What key reasoning step connects the supplied data to the conclusion?")}
            focus="基础机制" if not eng else "Core reasoning"
        pair=options.get(typ,("你能说明这一判断的依据吗？","What supports your initial conclusion?"))
        return focus,(pair[1] if eng else prefix+pair[0])
    if all_signals or (reason and boundary and evidence):
        # Treat coverage only as a cue to choose a conditional extension, not proof of mastery.
        if track=="professional":
            return ("迁移：决策反转","Which change in an observable indicator in this case would make you reverse your decision?" if eng else prefix+"哪项可观察指标发生什么变化会让你改变原来的决策？")
        return ("迁移：理论反例","Which change to a necessary assumption could overturn your explanation in this case?" if eng else prefix+"只改变哪一项必要假设就可能推翻你原来的理论预测？")
    if not signals and reason and boundary and not evidence:
        if track=="professional":
            return ("现实证据", "Which observable result would you check before acting on that conclusion?" if eng else prefix+"采取行动前，你会核对哪项可观察结果来支持这个判断？")
        return ("可检验证据", "What observation would help distinguish your explanation from a competing one?" if eng else prefix+"什么可观察结果能区分你提出的解释和其他可能解释？")
    return guide.get("focus") or _CONFIG[track][0]+"题内关注点", guide["followup"]


def make_track_coaching(question_id, interview_track, first_answer, revised_answer=None, question=None):
    qid=str(question_id or "").upper().strip()
    track=str(interview_track or "").lower().strip()
    if track not in TRACKS: raise ValueError("interview_track 仅支持 professional / academic")
    a=_normalize(first_answer); is_review=revised_answer is not None
    b=_normalize(revised_answer); joint=str(first_answer or "")+"；"+str(revised_answer or "")
    old_err=_error(qid,first_answer); new_err=_error(qid,revised_answer) if is_review else None
    plan=_PLANS.get((qid,track),[])
    from .track_guides import get_guide, criteria_signals
    guide=get_guide(qid,track)
    missing=[row for row in plan if not _match(first_answer,row[1])]
    if plan:
        focus,_,ask,task=(missing or [plan[-1]])[0]
        if not missing:
            if qid=="Q011":
                focus="迁移检验"
                ask=("如果贴息申请量上升但居民实际消费支出没有增加，你会如何调整政策判断？" if track=="professional" else
                     "如果同期收入预期明显好转，怎样检验你识别出的消费增长是否仍来自贴息？")
            elif track=="professional": ask="假设你的关键数据被修订，哪一种变化会让你推翻刚才的决策？"
            else: ask="什么样的反例会使你放弃刚才给出的机制解释？"
    elif guide:
        seen=criteria_signals(guide,first_answer)
        focus,ask=_guided_probe(track,question,guide,first_answer,seen)
        task=guide["scoring"][0]
    else:
        focus,ask,task=_default_plan(track,question)
    if old_err: focus,ask,task="先辨清概念",old_err[0],old_err[1]
    if not is_review:
        return dict(followup=ask,feedback="",improvement_task=task,concept_error=bool(old_err),focus=focus)
    unresolved=bool(new_err or old_err)
    if new_err:
        summary="重答仍包含需要澄清的概念判断。"+new_err[0]
        task=new_err[1]
    elif not b or b==a:
        summary="重答没有增加可辨认的新理由。"+ask
    elif old_err:
        # Quotations, questions or disowned propositions cannot establish correction.
        b = "；".join(_claim_clauses(revised_answer))
        # Lack of a repeated mistake does not demonstrate correction.
        if qid=="Q098" and old_err[0].startswith("这笔贴息"):
            clear=any(v in b for v in ("财政","预算")) and any(v in b for v in ("政策利率","降息","央行")) and any(v in b for v in ("不同","不等于","不是","并非","不变","没有","不改变","区别","而不是","不直接"))
        elif qid=="Q011" and old_err[0].startswith("这笔贴息"):
            clear=any(v in b for v in ("财政","预算")) and any(v in b for v in ("政策利率","降息","央行")) and any(v in b for v in ("不同","不等于","不是","并非","不变","不改变","区别","而不是","不直接"))
        elif qid=="Q011":
            clear=any(v in b for v in ("经营贷","经营贷款","非消费")) and any(v in b for v in ("不全","不等于","不只是","还包括","包含","也包括","并非"))
        elif qid=="Q098" and old_err[0].startswith("材料限定"):
            clear=("民营" in b or "中小微" in b) and any(v in b for v in ("符合","仅限","合格","只有","并非所有"))
        elif qid=="Q098":
            clear=("投资" in b or "扩产" in b) and any(v in b for v in ("未必","不一定","不必然","不代表","不意味着","仍不足","仍不"))
        elif qid=="Q001" and old_err[0].startswith("在题设"):
            clear=_is_shift_correction(revised_answer)
        elif qid=="Q001":
            clear=any(v in b for v in ("未必","不一定","不必然","不会挤出","利率不变"))
        elif qid=="Q077":
            clear="npv" in b and ("最大" in b or "更高" in b or "更大" in b)
        else: clear=False
        unresolved=not clear
        if clear:
            summary="重答出现了与参考方向一致的线索，可尝试重新限定初答中的判断；规则不能确认已经纠正。继续检验"+_CONFIG[track][0]+"方向的问题。"
            task=next((row[3] for row in plan if not _match(joint,row[1])),task)
        else: summary="重答没有重复原来的说法，但还不能确认概念已经分清。"+old_err[0]
    elif plan:
        added=[r[0] for r in plan if _match(joint,r[1]) and not _match(first_answer,r[1])]
        left=[r for r in plan if not _match(joint,r[1])]
        summary=("与初答相比，重答新增关键词线索："+("、".join(added))+"。" if added else
                 "重答有新表述，但仍需把判断与具体依据连起来。")
        if left:
            summary+="下一步补“"+left[0][0]+"”。"; task=left[0][3]
        else:
            summary="综合初答与重答，本方向的预设关键词线索均已出现；不能据此认定答对，可改变一个条件检验迁移。"
            task="保持其他条件不变，任选一个相反情景，说明何种观察会推翻你的原判断。"
    elif guide:
        signals=criteria_signals(guide,str(first_answer or "")+" "+str(revised_answer or ""))
        eng=isinstance(question,dict) and question.get("language")=="en"
        task=guide["scoring"][0]
        if signals:
            missing_indices=[i for i,item in enumerate(signals) if not item["mentioned"]]
            if missing_indices:
                i=missing_indices[0]
                terms=" / ".join(signals[i]["terms"][:3])
                summary=("No keyword signal for "+terms+". Compare your reasoning with the reference. A keyword check is not a grade." if eng else "本轮尚未检出与「"+terms+"」对应的关键词线索；请结合下方本题参考核对是否已解释其含义。规则检出不是语义判分。")
                task=guide["scoring"][min(i,len(guide["scoring"])-1)]
            else:
                summary=("The expected keyword signals are present. That is not proof of correctness; check your assumptions, reasoning and evidence." if eng else "本轮涉及本方向预设的关键词线索；不能据此判断理解或答案正确，请按下方标准自检推导、口径和依据。")
        else:
            summary=("Review the reference and the current track's criteria. The rule engine does not judge semantic correctness." if eng else "重答后，按本题当前方向的具体参考和评分关注点逐项自检。规则模式不对答案语义打分。")
    else:
        summary=("Check your revision against this criterion: " if isinstance(question,dict) and question.get("language")=="en" else "请用这项标准核对重答：")+task
    return dict(followup=ask,feedback=summary,improvement_task=task,
                concept_error=unresolved,focus=focus)
