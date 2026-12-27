import { practiceService as service } from '../03_服务适配/practice-service.js';
import { completedQuestionIds, questionCounts } from '../03_服务适配/question-progress.js';
import { reviewQueue } from '../03_服务适配/review-routine.js';
import { topicName } from '../03_服务适配/topic-catalog.js';
import { button, h, link, option } from './page-elements.js';

export function bankProgressCard(records) {
  const questions = service.listQuestions();
  const { done, remaining } = questionCounts(questions, completedQuestionIds(records));
  return `<section class="panel bank-progress-card" aria-labelledby="home-bank-title">
    <div>
      <h2 id="home-bank-title">题库进度</h2>
      <p>共 ${questions.length} 题 · 已做 <strong>${done}</strong> · 未做 <strong>${remaining}</strong></p>
      <progress value="${done}" max="${questions.length || 1}" aria-label="题库完成进度"></progress>
    </div>
    ${link('查看完整题单 →', 'growth/question-bank', 'button secondary')}
  </section>`;
}

export function masteryButton(questionId, mastered) {
  return button(mastered ? '已掌握' : '掌握', 'toggle-mastery', 'button secondary',
    `data-id="${h(questionId)}" aria-pressed="${mastered}"`);
}

export function questionBankProgress(filters = {}) {
  const questions = service.listQuestions();
  const completed = completedQuestionIds(service.list());
  const mastered = service.getMastered();
  const queued = new Set(reviewQueue().map(entry => entry.questionId));
  const totals = questionCounts(questions, completed);
  const filtered = service.questionsFor(filters);
  const subset = questionCounts(filtered, completed);
  const subjects = service.getCatalog();
  const subjectNames = new Map(subjects.flatMap(subject => subject.chapters.map(chapter => [chapter.id, subject.name])));
  const { types } = service.getQuestionFilters();
  return `<section class="question-bank-progress" aria-labelledby="bank-progress-title">
    <h2 id="bank-progress-title">题库进度</h2>
    <p class="bank-totals">共 <strong>${questions.length}</strong> 题 · 已做 <strong>${totals.done}</strong> · 未做 <strong>${totals.remaining}</strong></p>
    <progress value="${totals.done}" max="${questions.length || 1}" aria-label="题库完成进度"></progress>
    <p class="small muted">完成初答、追问和重答的一轮计为已做。同一题只计一次。标记掌握后，系统抽题会跳过该题。</p>
    <div class="filters bank-filters">
      <label>科目 <select data-bank-filter name="subjectId">${option('', '全部科目', filters.subjectId || '')}
        ${subjects.map(item => option(item.id, item.name, filters.subjectId || '')).join('')}</select></label>
      <label>题型 <select data-bank-filter name="type">${option('', '全部题型', filters.type || '')}
        ${types.map(type => option(type, type, filters.type || '')).join('')}</select></label>
    </div>
    <p class="small muted" role="status">筛选结果 ${filtered.length} 题 · 已做 ${subset.done} / 未做 ${subset.remaining}</p>
    ${filtered.length ? `<ul class="bank-question-list">${filtered.map(question => {
      const id = question.question_id;
      const done = completed.has(id);
      return `<li data-bank-question="${h(id)}">
        <div><p class="small muted">${h(id)} · ${h(subjectNames.get(service.getChapter(id)?.id) ?? '')} · ${h(question.type)}</p>
          <h3>${h(topicName(question.topic))}</h3></div>
        <div class="actions"><span class="bank-status${done ? ' bank-status-done' : ''}">${done ? '已做' : '未做'}</span>
          ${masteryButton(id, mastered.has(id))}
          ${button(queued.has(id) ? '已加入待重练' : '待重练', 'toggle-bank-review', 'button secondary',
            `data-id="${h(id)}" aria-pressed="${queued.has(id)}"`)}</div>
      </li>`;
    }).join('')}</ul>` : '<p class="empty">没有符合条件的题目。</p>'}
  </section>`;
}
