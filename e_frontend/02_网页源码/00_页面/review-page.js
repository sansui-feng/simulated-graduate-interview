import { badge, swapButton, review } from './interview-track.js';
import { questionSourceLabel } from '../03_服务适配/question-source.js';
import { practiceService as service, online } from '../03_服务适配/practice-service.js';
import { button, h, link, modes, safeLink, sectionNav, title } from './page-elements.js';
import { questionMaterial, questionStem } from './question-content.js';
import { topicName } from '../03_服务适配/topic-catalog.js';

function answerCard(label, answer) {
  return `<section class="panel response"><h2>${label}</h2>
    ${answer.input === 'voice' ? `<p class="small muted">语音 · ${Math.round(answer.duration ?? 0)} 秒${answer.demo ? ' · 演示转写' : ''}</p>` : ''}
    <p class="answer-copy">${h(answer.text)}</p></section>`;
}

export function reviewPage(record) {
  const saved = service.getReview().includes(record.question.question_id);
  const evidence = service.evidence(record.id);
  const group = record.groupId && service.getGroup(record.groupId);
  const groupAttrs = group ? `data-id="${h(group.id)}"` : '';
  const canContinue = group && !group.endedAt && group.completed.length < group.size;
  return `${link('← 练习首页', '', 'back-link')}${title('练习复盘', h(topicName(record.question.topic)), modes[record.mode][0] + ' · 已完成')}
  ${badge(record.interviewTrack)}
  ${sectionNav([['review-answers', '作答回看'], ['review-feedback', '反馈'], ['review-material', '相关资料']])}
  <section class="review-lead panel"><div><p class="overline">下次练习重点</p><h2>${h(record.gap)}</h2></div>
    <div class="actions">${button('同题重练', 'repeat', 'button primary')}${swapButton(record.interviewTrack)}${button(saved ? '已加入待重练' : '加入待重练', 'save-review', 'button secondary', `aria-pressed="${saved}"`)}</div></section>
  <div class="compare jump-target" id="review-answers" tabindex="-1">
    ${answerCard('初答', record.answers.initial)}
    <section class="panel response review-followup"><h2>追问</h2><p class="answer-copy">${h(record.followup)}</p></section>
    ${answerCard('重答', record.answers.revision)}
  </div>
  <section class="panel response jump-target" id="review-feedback" tabindex="-1"><h2>反馈与分项评价</h2><p class="small muted">${online ? (record.providerMode === 'compatible' ? '模型生成反馈，仅作练习建议。' : '规则反馈仅作练习建议，不作能力评价。') : '本地演示反馈'}</p><p>${h(record.feedback)}</p>
    <dl class="scores">${service.scores(record.id).map(item => `<div><dt>${h(item.title)} <span>${h(item.status)}</span></dt><dd>${h(item.detail)}</dd></div>`).join('')}</dl></section>
  ${review(record)}
  <section class="panel response jump-target" id="review-material" tabindex="-1"><h2>知识点与相关资料</h2><p class="muted">知识点 · ${h(topicName(record.question.topic))} · ${h(questionSourceLabel(record.question))}</p>
    ${evidence.length ? evidence.map(item => `<details class="material"><summary>${h(item.title)}</summary><div><p>${h(item.summary)}</p><p class="small muted">${h(item.locator)}</p>${(item.urls ?? [item.url]).filter(safeLink).map((url, index) => `<a class="quiet-link" href="${h(url)}" target="_blank" rel="noopener noreferrer">查看来源 ${index + 1} ↗</a>`).join(' ')}</div></details>`).join('') : '<p class="empty">本轮暂无可引用资料。</p>'}
    ${online && record.evidenceState ? `<p class="small muted">检索状态：${h(({ found: '已找到可核对资料', not_found: '未命中', error: '资料服务暂不可用', skipped: '本题未触发检索' })[record.evidenceState.status] ?? record.evidenceState.status)}。 ${h(record.evidenceState.gap)} ${h((record.evidenceState.evidence_gaps ?? []).filter(value => typeof value === 'string').join('；'))}</p>` : ''}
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
  </div>`;
}
