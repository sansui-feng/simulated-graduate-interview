import { recoveredDrafts } from './draft-recovery.js';
import { masteryButton } from './question-bank-progress.js';
import { previousReview, reviewSchedule } from './review-center.js';
import { improvementFor } from '../03_服务适配/review-routine.js';
import { badge, swapButton, review } from './interview-track.js';
import { learningLayout } from './learning-extension.js';
import { coachLabel, recordCoach } from '../03_服务适配/coach-label.js';
import { questionSourceLabel } from '../03_服务适配/question-source.js';
import { practiceService as service, online } from '../03_服务适配/practice-service.js';
import { button, h, link, modes, safeLink, sectionNav, title } from './page-elements.js';
import { questionMaterial, questionStem } from './question-content.js';
import { detailsForB, renderDiagnosis } from './review-feedback.js';
import { topicName } from '../03_服务适配/topic-catalog.js';

function answerCard(label, answer, note = '') {
  return `<section class="panel response"><h2>${label}</h2>
    ${note ? `<p class="small muted">${h(note)}</p>` : ''}
    ${answer.input === 'voice' ? `<p class="small muted">语音 · ${Math.round(answer.duration ?? 0)} 秒${answer.demo ? ' · 演示转写' : ''}</p>` : ''}
    <p class="answer-copy">${h(answer.text)}</p></section>`;
}

function replayLinks(record) {
  if(record.providerProvenance?.revision?.model!=='B-v2.1-replay')return '';
  const labels=['推理跳步','结论过度','条件变式','表现完整','信息不足'];
  const items=service.list().filter(r=>r.providerProvenance?.revision?.model==='B-v2.1-replay').sort((a,b)=>a.createdAt-b.createdAt);
  return `<section class="panel response" id="replay"><h2>B 岗演练回放</h2><p>以下为同一道题的固定演练，未调用在线模型。</p>
    <div class="actions" style="flex-wrap:wrap">${items.map((r,i)=>link(labels[i]||'查看样例','review/'+r.id,'button '+(r.id===record.id?'primary':'secondary'))).join('')}</div></section>`;
}

export function reviewPage(record) {
  const evidence = service.evidence(record.id);
  const group = record.groupId && service.getGroup(record.groupId);
  const groupAttrs = group ? `data-id="${h(group.id)}"` : '';
  const canContinue = group && !group.endedAt && group.completed.length < group.size;
  const directionReview = review(record);
  return `${link('← 练习首页', '', 'back-link')}${title('练习复盘', h(topicName(record.question.topic)), modes[record.mode][0] + ' · 已完成')}
  ${learningLayout('复盘', `${badge(record.interviewTrack)}
  ${sectionNav([['review-answers', '作答回看'], ['review-feedback', '反馈'], ...(directionReview ? [['review-direction', '方向参考']] : []), ['review-material', '相关资料']])}
  ${replayLinks(record)}
  <section class="review-lead panel"><div><p class="overline">下次练习重点</p><h2>${h(improvementFor(record) || '回看这一题的作答和反馈')}</h2></div>
    <div class="actions">${button('同题重练', 'repeat', 'button primary')}${swapButton(record.interviewTrack)}</div>
    <div class="review-mark-actions"><div>${masteryButton(record.question.question_id, service.getMastered().has(record.question.question_id))}</div>${reviewSchedule(record)}</div>
  </section>
  ${previousReview(record)}
  <div class="compare jump-target" id="review-answers" tabindex="-1">
    ${answerCard('初答', record.answers.initial)}
    <section class="panel response review-followup"><h2>追问</h2><p class="small muted">${h(coachLabel(recordCoach(record, 'initial', online)))}</p><p class="answer-copy">${h(record.followup)}</p>${renderDiagnosis(record.evidenceByPhase?.initial?.coach?.diagnosis)}</section>
    ${answerCard('重答', record.answers.revision, record.evidenceByPhase?.revision?.coach?.answer_join === 'followup_only' ? '本次只回答了追问' : '')}
  </div>
  ${recoveredDrafts(record)}
  <section class="panel response jump-target" id="review-feedback" tabindex="-1"><h2>反馈与补差建议</h2><p class="small muted">${h(coachLabel(recordCoach(record, 'revision', online)))}</p>${detailsForB(record)}
    <dl class="scores">${service.scores(record.id).map(item => `<div><dt>${h(item.title)} <span>${h(item.status)}</span></dt><dd>${h(item.detail)}</dd></div>`).join('')}</dl></section>
  ${directionReview}
  <section class="panel response jump-target" id="review-material" tabindex="-1"><h2>知识点与相关资料</h2><p class="muted">知识点 · ${h(topicName(record.question.topic))} · ${h(questionSourceLabel(record.question))}</p>
    ${evidence.length ? evidence.map(item => `<details class="material"><summary>${item.phase ? (item.phase === "initial" ? "追问 · " : "反馈 · ") : ""}${h(item.title)}</summary><div>${item.groundedQuote ? `<p><strong>引用原句：</strong>${h(item.groundedQuote)}</p>` : ""}${item.groundedQuote?`<details><summary>展开资料片段</summary><p>${h(item.summary)}</p></details>`:`<p>${h(item.summary)}</p>`}<p class="small muted">${h(item.locator)} ${item.ocr?" · OCR 转录，页码待原页核对":""}</p>${item.supports ? `<p class="small muted">资料支持的判断：${h(item.supports)}</p>` : ''}${(item.urls ?? [item.url]).filter(safeLink).map((url, index) => `<a class="quiet-link" href="${h(url)}" target="_blank" rel="noopener noreferrer">查看来源 ${index + 1} ↗</a>`).join(' ')}</div></details>`).join('') : '<p class="empty">本轮暂无可引用资料。</p>'}
    ${online ? ['initial','revision'].map(phase=>{
      const state=record.evidenceByPhase?.[phase];
      if (!state) return '';
      const label=({found:'检索到候选资料',not_found:'未命中',error:'资料服务暂不可用',skipped:'本题未触发检索'})[state.status]??state.status;
      const cited=state.sources?.length??0;
      return `<p class="small muted">${phase==='initial'?'追问':'反馈'}检索状态：${h(label)}；${cited?'引用 '+cited+' 条':'无已确认引用'}。 ${h(state.gap)} ${h((state.evidence_gaps??[]).flatMap(value=>typeof value==='string'?[value]:value.items??[]).join('；'))}</p>`;
    }).join('') : ''}
    <details class="material"><summary>回看完整题面</summary>
      <div class="review-question-content">
        ${questionStem(record.question.stem, record.question.language)}
        ${record.question.material ? questionMaterial(record.question.material, record.question.language) : ''}
        <p class="source">${h(record.question.source)}</p>
      </div>
    </details>
  </section>
  <div class="actions">
    ${group ? `${canContinue ? button('继续本场 →', 'next-in-group', 'button primary', groupAttrs) : ''}
      ${link(group.endedAt ? '查看整场复盘' : '查看本场进度', 'group-review/' + group.id)}` :
      `${button('再抽一题 →', 'next', 'button primary')}${link('查看成长记录', 'growth')}`}
  </div>`)}`;
}
