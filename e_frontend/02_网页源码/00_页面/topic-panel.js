import { completedQuestionIds, questionCounts } from '../03_服务适配/question-progress.js';
import { topicName } from '../03_服务适配/topic-catalog.js';
import { practiceService as service, online } from '../03_服务适配/practice-service.js';
import { button, h, option } from './page-elements.js';

export function topicPanel(filters) {
  const subjects = service.getCatalog();
  const subject = subjects.find(item => item.id === filters.subjectId);
  const { types, topics } = service.getQuestionFilters(filters);
  const scope = { language: filters.language, type: filters.type };
  const completed = completedQuestionIds(service.list());
  const progress = filters => {
    const { done, remaining } = questionCounts(service.questionsFor(filters), completed);
    return `已做 ${done} / 未做 ${remaining}`;
  };
  const count = service.drawCount(filters);
  const total = service.countQuestions(filters);
  return `<div class="topic-layout">
    <aside class="subject-list" aria-label="科目">
      <h2>科目</h2>${online?'<p class="small muted">章节为 E 暂定映射，未按学校或年份标注。</p>':''}
      <div>${[{ id: '', name: '全部科目' }, ...subjects].map(item =>
        button(`${h(item.name)}<small>${progress({ ...scope, subjectId: item.id })}</small>`,
          'select-subject', 'subject-choice', `data-id="${h(item.id)}" aria-pressed="${filters.subjectId === item.id}"`)).join('')}</div>
    </aside>
    <div class="topic-chapters">
      <h2>${subject ? h(subject.name) : '按章节练习'}</h2>
      <p class="muted small">${subject ? h(subject.book) : '选一个科目查看教材目录，也可以练习全部科目。'}</p>
      ${subject ? `<label>教材章节 <select name="chapterId">${option('', '全部章节 · ' + progress({ ...scope, subjectId: subject.id }), filters.chapterId)}
        ${subject.chapters.map(chapter => option(chapter.id,
          chapter.title + ' · ' + progress({ ...scope, chapterId: chapter.id }), filters.chapterId)).join('')}</select></label>` : ''}
      <details class="topic-filters" ${filters.detailsOpen ? 'open' : ''}><summary>语言与题型${filters.language || filters.type || filters.topic ? ' · 已筛选' : ''}</summary>
        <div class="filters">
          <label>语言 <select name="language">${option('', '全部语言', filters.language)}${option('zh', '中文', filters.language)}${option('en', '英文', filters.language)}</select></label>
          <label>题型 <select name="type">${option('', '全部题型', filters.type)}${types.map(item => option(item, item, filters.type)).join('')}</select></label>
          ${filters.chapterId ? `<label>知识点 <select name="topic">${option('', '整章', filters.topic)}${topics.map(item => option(item, topicName(item), filters.topic)).join('')}</select></label>` : ''}
        </div>
      </details>
      <p id="filter-result" role="status">${count ? `找到 ${count} 道可抽题目${total > count ? '，已跳过 ' + (total - count) + ' 道掌握题' : ''}。` :
        total ? '当前范围内的题目都已掌握。可以更换章节或取消掌握标记。' : '没有符合条件的题目。可以换一个章节，或调整语言和题型。'}</p>
    </div>
  </div>`;
}
