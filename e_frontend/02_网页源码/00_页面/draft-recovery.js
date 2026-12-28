import { h } from './page-elements.js';
export function recoveredDrafts(record,phases=['initial','revision']){
  return phases.filter(p=>record.answers?.[p] && record.drafts?.[p] && record.drafts[p]!==record.answers[p].text).map(p=>
    '<details class="panel response"><summary>'+(p==='initial'?'初答':'重答')+
    '未提交草稿（可复制，未计入评价）</summary><p class="answer-copy">'+h(record.drafts[p])+'</p></details>').join('');
}
