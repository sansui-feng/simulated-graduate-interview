/* Session fields come from the saved record, never the current setup preference. */
const tracks=Object.freeze({
  professional:{label:'专硕', description:'说明决策依据，考虑实际约束。'},
  academic:{label:'学硕', description:'讲清理论机制、假设与适用条件。'}
});
const prefKey='jingwei-v13/last-track';
const text=x=>typeof x==='string'?x:'';
const esc=x=>text(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const known=x=>x==='academic'||x==='professional';
export function preferred(){try{const x=localStorage.getItem(prefKey);return known(x)?x:'professional'}catch{return 'professional'}}
export function remember(x){if(!known(x))return;try{localStorage.setItem(prefKey,x)}catch{}}
export function label(track){return known(track)?tracks[track].label:'旧版未选择方向'}
export function alternate(track){return track==='academic'?'professional':'academic'}
export function setup(mode,questions){
  const current=preferred();
  const options=Object.entries(tracks).map(([k,v])=>`<label class="jw-track-option"><input type="radio" name="interview_track" value="${k}" ${k===current?'checked':''} required><span><strong>${v.label}</strong><small>${v.description}</small></span></label>`).join('');
  const grouped=new Map();
  for (const q of questions) {
    if (!q || !q.question_id || !q.topic) continue;
    const id=q.question_id, parts=q.topic.split('>').map(s=>s.trim()), subject=parts[0], title=parts.at(-1);
    if (!grouped.has(subject)) grouped.set(subject,[]);
    grouped.get(subject).push({id,title});
  }
  const choices=Array.from(grouped.values()).flat();
  const opts=Array.from(grouped,([subject,items])=>`<optgroup label="${esc(subject)}">${items.map(({id,title})=>`<option value="${esc(id)}">${esc(id)} · ${esc(title)}</option>`).join('')}</optgroup>`).join('');
  return `<fieldset class="jw-fieldset"><legend>本场面试方向</legend><div class="jw-track-options">${options}</div><p class="small muted">同一份题面，两种追问方式。本场开始后方向固定。</p></fieldset>`+
    (mode==='random' && choices.length ? `<div class="jw-demo-choice"><label>选题方式<input type="search" name="question_search" placeholder="按题号、科目或知识点筛选" autocomplete="off"></label><select aria-label="指定题目" name="demo_question"><option value="">随机抽题</option>${opts}</select><small class="muted">全部 ${choices.length} 道均可指定；指定题按单题练习，可在复盘后换方向再答。</small><p class="small muted" data-question-count></p></div>`:'')
}
let selectedQ='';
export function draftQuestion(){return selectedQ}
export function onSetupInput(field){
 if(field?.name!=='question_search')return;
 const pick=field.form?.elements.demo_question;if(!pick)return;
 const term=field.value.trim().toLowerCase();let n=0;
 for(const opt of pick.options){
   if(!opt.value)continue;
   const match=!term||(opt.textContent+" "+(opt.parentElement.label||"")).toLowerCase().includes(term);
   opt.hidden=!match && opt.value!==pick.value;opt.disabled=!match && opt.value!==pick.value;if(match)n++;
 }
 for(const g of pick.querySelectorAll('optgroup'))g.hidden=!Array.from(g.children).some(o=>!o.hidden);
 const line=field.form.querySelector('[data-question-count]');if(line)line.textContent=term?'匹配 '+n+' 道':'';
}
export function onSetupChange(field){
  if(field?.form?.dataset.form!=='choose')return;
  if(field.name==='interview_track'){remember(field.value);return}
  if(field.name==='demo_question'){selectedQ=field.value;onSetupInput(field.form.elements.question_search);const count=field.form.elements.questionCount;if(count){count.disabled=!!selectedQ;if(selectedQ)count.value='1'}}
}
export function afterSetupRender(){const form=document.querySelector('form[data-form="choose"]'),pick=form?.elements.demo_question;if(pick && selectedQ){pick.value=selectedQ;onSetupChange(pick)}}
export function badge(track){return `<p class="jw-badge"><span>本场方向</span><strong>${label(track)}</strong></p>`}
export function swapButton(track){if(!known(track))return '';return `<button class="button secondary" type="button" data-action="repeat-other-track">换${label(alternate(track))}练同一题</button>`}
function safeUrl(s){try{const u=new URL(s);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password?u.href:''}catch{return ''}}
function displayPath(path) {
  const s=text(path).trim();
  if (/^(?:file:|[a-z]:[\\/]|[\\/\\\\~])/i.test(s)) return s.split(/[\\/]/).pop()||'';
  return s;
}
function sourcesHTML(list) {
  const statuses={source_checked:'已核原文',original_pdf_checked:'已核教材原页',local_transcript_checked:'已核教材转录',local_data_checked:'已核本地数据',verified:'已核验',candidate:'候选，待核'};
  const kinds={policy:'政策原文',news:'财经新闻',data:'指标数据',indicator:'指标数据',textbook:'教材'};
  const groups=new Map();
  for(const row of list) {
    if(!row||typeof row!=='object')continue;
    const key=JSON.stringify([row.title,row.path,row.url,row.document_number]);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(row);
  }
  return Array.from(groups.values(),rows=>{
    const s=rows[0],href=safeUrl(s.url),status=statuses[s.verification]||'核验状态见原始资料',kind=kinds[s.kind]||'资料';
    const dates=[s.signed_date?'成文 '+s.signed_date:'',s.published_date?'公布 '+s.published_date:'',s.effective_date?'施行 '+s.effective_date:''].filter(Boolean).map(esc).join(' · ');
    const sections=rows.map(r=>`<section class="jw-paragraph"><p class="small muted">${s.kind==='policy'||s.kind==='news'?'资料库原文段落：':''}${esc(r.locator)||'待定位'}</p>${r.claim?`<p>${esc(r.claim)}</p>`:''}${r.limitation?`<p class="small muted">解读边界：${esc(r.limitation)}</p>`:''}</section>`).join('');
    return `<li><details ${s.kind==='textbook'?'open':''}><summary><span class="jw-source-kind">${kind}</span><strong>${esc(s.title)||'资料来源'}</strong>${rows.length>1?`<small> · ${rows.length} 处依据</small>`:''}</summary><div class="jw-source-open"><p class="small muted">${esc(s.document_number)} ${status}</p>${dates?`<p class="small muted">${dates}</p>`:''}${sections}${s.path?`<p class="small muted jw-locator">本地出处：${esc(displayPath(s.path))}</p>`:''}${href?`<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">查看原始出处 ↗</a>`:''}</div></details></li>`
  }).join('');
}
export function review(r){
  const v=r.trackReview;
  if(r.stage!=='complete'||!v||!known(r.interviewTrack))return '';
  const sources=Array.isArray(v.sources)?v.sources:[],gaps=Array.isArray(v.source_gaps)?v.source_gaps.filter(text):[];
  return `<section class="jw-review panel response jump-target" id="review-direction" tabindex="-1"><p class="overline">${label(r.interviewTrack)} · 本轮复盘</p><h2>下一步怎么改</h2><p>${esc(v.improvement_task)||'本轮没有返回专门的改进任务。'}</p>
    ${Array.isArray(v.reference_answer)&&v.reference_answer.length?`<details class="jw-answer" open><summary>本题 · ${label(r.interviewTrack)}参考答案与评分关注</summary><p class="small muted">${esc(v.reference_note)}</p><h3>本方向答题思路</h3><ul>${v.reference_answer.map(x=>`<li>${esc(x)}</li>`).join('')}</ul><h3>评分关注 / 自检</h3><ol>${(v.scoring_criteria||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ol>${v.criterion_signals?.length?`<p class="small muted">规则关键词线索（不代表正确或得分）：${v.criterion_signals.filter(x=>x.mentioned).length} / ${v.criterion_signals.length}</p>`:''}<details><summary>共同基础与易错点</summary><ul>${(v.shared_reference||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul><ul>${(v.common_errors||[]).map(x=>`<li>易错：${esc(x)}</li>`).join('')}</ul></details></details>`:''}
    <h3>这次用了哪些依据</h3>${sources.length?`<ul class="jw-source-list">${sourcesHTML(sources)}</ul>`:'<p class="muted">本轮没有可回查的方向来源。</p>'}
    ${gaps.length?`<div class="jw-gap"><strong>尚缺的证据</strong><ul>${gaps.map(v=>`<li>${esc(v)}</li>`).join('')}</ul></div>`:''}</section>`
}
