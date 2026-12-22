"""Read-only internal audit. Never import this module into the student API."""
import json, re
from pathlib import Path
from .question_bank import BANK_PATH
ROOT=Path(__file__).resolve().parents[1]
CHAPTER_BY_HEADING={'宏观经济学 · 失业':'mankiw-9-ch7','微观经济学 · 垄断行为':'varian-9-ch26','投资学 · 有效市场假说':'bodie-9-ch8','货币银行学 · 货币供给过程':'mishkin-11-ch14'}
def audit(markdown,bank,catalog):
    chapters={c['id'] for s in catalog['subjects'] for c in s['chapters']}
    ids={q['question_id'] for q in bank};stems={q['stem'].strip() for q in bank}
    rows=[];seen=set();chapter=None;current=None
    for line in markdown.splitlines():
        if line.startswith('## '):chapter=CHAPTER_BY_HEADING.get(line.removeprefix('## ').strip());current=None
        elif m:=re.fullmatch(r'### (AI-C\d+) · (.+)',line):
            name,title=m.groups()
            if not chapter or chapter not in chapters or name in seen or name in ids:raise ValueError('候选 ID 或章节异常：'+name)
            seen.add(name);current={'candidate_id':name,'chapter_id':chapter,'status':'pending_abc','title':title};rows.append(current)
        elif current and line.startswith('- **题干**：'):
            stem=line.removeprefix('- **题干**：').strip()
            if not stem or stem in stems:raise ValueError('候选题干为空或已出现在学生题库：'+current['candidate_id'])
            current['checked']=True
    if not rows or not all(r.pop('checked',False) for r in rows):raise ValueError('候选列表缺少可核查题干')
    return rows
def main():
    results=audit(next((ROOT/'e_frontend/01_D岗联调').glob('05_AI补题候选*')).read_text(),json.loads(BANK_PATH.read_text()),json.loads((ROOT/'d_backend/e_catalog.json').read_text()))
    print(json.dumps({'active_question_count':len(json.loads(BANK_PATH.read_text())), 'candidate_count':len(results),'publish_action':False,'candidates':results},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
