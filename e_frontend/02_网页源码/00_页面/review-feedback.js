import { h } from './page-elements.js';

// B v2.1 records coexist with old list-of-string snapshots and generic feedback.
const gapLabels = {reasoning:'推理环节',knowledge:'知识点',evidence:'证据缺口'};
const issueLabels = {concept_error:'概念或方向错误',reasoning_gap:'推理跳步',overreach:'结论过度',complete:'迁移检验'};
const list = x => Array.isArray(x) ? x.filter(Boolean) : [];
const points = (heading, items) => items.length ? `<h3>${heading}</h3><p>${items.map(h).join('<br>')}</p>` : '';
function gap(point) {
  if (typeof point === 'string') return `<p>${h(point)}</p>`;
  if (!point || typeof point.point !== 'string') return '';
  return `<p>${gapLabels[point.type] ? `<strong>${gapLabels[point.type]}：</strong>` : ''}${h(point.point)}${point.quote ? `<br><span class="small muted">原话 · ${h(point.quote)}</span>` : ''}</p>`;
}
export function renderDiagnosis(d) {
  if (!d || !(d.reason || d.issue_quote || issueLabels[d.issue_type])) return '';
  return `<details class="material"><summary>追问依据${issueLabels[d.issue_type] ? ' · '+issueLabels[d.issue_type] : ''}</summary><div>${d.reason ? `<p>${h(d.reason)}</p>` : ''}${d.issue_quote ? `<p class="small muted">原话 · ${h(d.issue_quote)}</p>` : ''}</div></details>`;
}
export function detailsForB(record) {
  const result=record.evidenceByPhase?.revision?.coach;
  const fallback = `<p style="white-space:pre-line">${h(record.feedback)}</p>`;
  if(!result)return fallback;
  const task=result.improvement_task;
  const labels={solid:'已讲清',partial:'可展开',missing:'待补充',not_applicable:'本题不涉及'};
  const dimensions=list(result.assessment?.dimensions);
  const correct=list(result.correct_parts), added=list(result.newly_added).filter(v=>!correct.includes(v));
  const missing=list(result.still_missing);
  const explanation=typeof result.explanation === 'string' && ![...correct,...added].includes(result.explanation) ? result.explanation:'';
  const structured=correct.length||added.length||explanation;
  return `${result.status==='degraded'?`<p>资料或回答有限 · ${h(result.degrade_note)}</p>`:''}
  ${structured ? points('已经讲清',correct)+points('这次补上的地方',added) : fallback}
  ${missing.length?`<h3>还可以补充</h3>${missing.map(gap).join('')}`:''}
  ${explanation?`<h3>简短解释</h3><p>${h(explanation)}</p>`:''}
  ${dimensions.length?`<h3>分项反馈</h3><dl class="scores">${dimensions.map(d=>`<div><dt>${h(d.label)} <span>${h(labels[d.level])}</span></dt><dd>${h(d.comment)}${d.quote?`<p class="small muted">原话 · ${h(d.quote)}</p>`:''}</dd></div>`).join('')}</dl>`:''}
  ${task?`<h3>下一次练习 · ${h(task.title)}</h3><p>${h(task.task)}</p><p class="small muted">自查 · ${h(task.done_when)}</p>`:''}
  ${result.retrieval_gap && result.retrieval_gap !== record.evidenceByPhase?.revision?.gap?`<p class="small muted">依据缺口 · ${h(result.retrieval_gap)}</p>`:''}`;
}
