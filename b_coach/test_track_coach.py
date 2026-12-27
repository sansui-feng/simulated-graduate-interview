"""Reproduce A/B offline coaching checks with Python 3; --save writes examples locally only."""
import sys,json,re
from pathlib import Path
from collections import Counter
RUNTIME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(RUNTIME))
from d_backend.track_coach import make_track_coaching as coach, model_track_instruction as instruction
from d_backend.question_bank import load_questions

def run():
    bank={q["question_id"]:q for q in load_questions()}
    first="贴息能降低企业融资成本，可能带动投资，但仅凭政策文件不能断定企业已扩产。"
    revised={
        "professional":"我先估算扩产的增量现金流。如果按一致口径贴现后的净现值为正，才考虑上这条生产线；若订单下滑导致净现值为负，即使有贴息也不扩产。",
        "academic":"在预期需求和风险不变时，融资成本下降会降低资本使用成本和投资门槛；部分原本边际回报不足的项目才会转为可行。若需求同时下降，投资未必增加。",
    }
    wrong="贷款贴息就是央行降息，不一定会增加投资。"
    correct="贴息由财政承担，只影响合格贷款的实际付息，不改变央行的政策利率。"
    out={}; checks=[]
    def check(name, t): assert t,name; checks.append(name)
    check("300道题、四类均有覆盖",len(bank)==300 and len(set(q["type"] for q in bank.values()))==4)
    for tr in ("professional","academic"):
        q=bank["Q098"]
        ru=coach("Q098",tr,first,None,q); review=coach("Q098",tr,first,revised[tr],q)
        err=coach("Q098",tr,wrong,None,q); retry=coach("Q098",tr,wrong,correct,q)
        out[tr]={"同题初答":first,"追问":ru,"重答":revised[tr],"反馈":review,"纠错初答":wrong,"优先纠错":err,"纠正重答":correct,"重答后纠错":retry}
        check(tr+"同题对照",not ru["concept_error"] and ("扩产" in ru["followup"] if tr=="professional" else "门槛" in ru["followup"]))
        check(tr+"复盘图不同于改进任务",bool(review["feedback"]) and review["feedback"]!=review["improvement_task"])
        check(tr+"同一概念错误优先",err["concept_error"] and err["focus"]=="先辨清概念" and "谁出钱" in err["followup"])
        check(tr+"纠正后不延续错误标签",not retry["concept_error"] and "重新限定" in retry["feedback"])
        check(tr+"答非所问不能洗掉错误",coach("Q098",tr,wrong,"我还想谈一谈通货膨胀。",q)["concept_error"])
        check(tr+"重复错误保留标签",coach("Q098",tr,first,wrong,q)["concept_error"])
        check(tr+"否定不是认错",not coach("Q098",tr,"不能说贴息就是央行降息。",None,q)["concept_error"])
        check(tr+"被转述的错误不算作学生观点",not coach("Q098",tr,"有人说贴息就是降息，但二者的支付方不同。",None,q)["concept_error"])
        check(tr+"Q001理论回归",bool(coach("Q001",tr,"政府购买增加可能挤出投资。",None,bank["Q001"])["followup"]))
        check(tr+"Q001初答直接判错对照",coach("Q001",tr,"政府购买增加使LM曲线右移",None,bank["Q001"])["concept_error"])
        check(tr+"全部正式题可生成两阶段结构",all(coach(k,tr,"初答","重答",q)["improvement_task"] for k,q in bank.items()))
        check(tr+"真实模型提示带共同纠错和方向边界", "先澄清" in instruction(tr,"Q098") and "不能从单份" in instruction(tr,"Q098"))
    check("不是换个方向标签，追问、改进任务都不同",out["professional"]["追问"]["followup"]!=out["academic"]["追问"]["followup"] and out["professional"]["反馈"]["improvement_task"]!=out["academic"]["反馈"]["improvement_task"])
    check("纠错优先级不依方向改变",out["professional"]["优先纠错"]["followup"]==out["academic"]["优先纠错"]["followup"])
    try: coach("Q098","doctoral","",None); raise AssertionError("意外接纳第三方向")
    except ValueError: checks.append("不接纳直博或其他非法方向")
    return {"执行方式":"桌面 v13 本地 Python，实际规则函数运行。学生答语为构造用例；非真实学生反馈、非付费 API 实测。","检查":checks,"Q098同题记录":out}
if __name__=="__main__":
    r=run()
    if "--save" in sys.argv:
        (Path(__file__).parent/"双方向_实际规则运行.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f'PASS {len(r["检查"])} 项 A/B 验收；2 轨 × 300 道范围检查。')
    for tr,d in r["Q098同题记录"].items():
        print(tr, d["追问"]["followup"], "→", d["反馈"]["feedback"])
