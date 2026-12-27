import { topicName } from '../03_服务适配/topic-catalog.js';
import { doneIndex, coverage } from '../03_服务适配/question-progress.js';
import { practiceService as service, online } from '../03_服务适配/practice-service.js';
import { button, h, option } from './page-elements.js';

export function topicPanel(filters) {
  const subjects = service.getCatalog();
  const subject = subjects.find(item => item.id === filters.subjectId);
  const { types, topics } = service.getQuestionFilters(filters);
  const scope = { language: filters.language, type: filters.type };
  const count = service.countQuestions(filters);
  const done = doneIndex(service.list());
  const scoped = service.listQuestions().filter(q => (!scope.language || q.language === scope.language) && (!scope.type || q.type === scope.type));
  const stats = match => coverage(scoped, done, q => match(service.classify(q.question_id)));
  const status = s => `已做 ${s.done} / 未做 ${s.undone}`;
  return `<div class="topic-layout">
    <aside class="subject-list" aria-label="科目">
      <h2>科目</h2>${online?'<p class="small muted">章节为 E 暂定映射，未按学校或年份标注。</p>':''}
      <div>${[{ id: '', name: '全部科目' }, ...subjects].map(item => {
        const s = stats(c => !item.id || c?.subjectId === item.id);
        return button(`${h(item.name)}<small>${status(s)}</small>`,
          'select-subject', 'subject-choice', `data-id="${h(item.id)}" aria-pressed="${filters.subjectId === item.id}"`);
      }).join('')}</div>
    </aside>
    <div class="topic-chapters">
      <h2>${subject ? h(subject.name) : '按章节练习'}</h2>
      <p class="muted small">${subject ? h(subject.book) : '选一个科目查看教材目录，也可以练习全部科目。'}</p>
      ${subject ? `<label>教材章节 <select name="chapterId">${option('', '全部章节', filters.chapterId)}
        ${subject.chapters.map(chapter => {
          const s = stats(c => c?.chapterId === chapter.id);
          return option(chapter.id, chapter.title + ' · ' + status(s), filters.chapterId);
        }).join('')}</select></label>` : ''}
      <details class="topic-filters" ${filters.detailsOpen ? 'open' : ''}><summary>语言与题型${filters.language || filters.type || filters.topic ? ' · 已筛选' : ''}</summary>
        <div class="filters">
          <label>语言 <select name="language">${option('', '全部语言', filters.language)}${option('zh', '中文', filters.language)}${option('en', '英文', filters.language)}</select></label>
          <label>题型 <select name="type">${option('', '全部题型', filters.type)}${types.map(item => option(item, item, filters.type)).join('')}</select></label>
          ${filters.chapterId ? `<label>知识点 <select name="topic">${option('', '整章', filters.topic)}${topics.map(item => option(item, topicName(item), filters.topic)).join('')}</select></label>` : ''}
        </div>
      </details>
      <p id="filter-result" role="status">${count ? `找到 ${count} 道题目` : '没有符合条件的题目。可以换一个章节，或调整语言和题型。'}</p>
    </div>
  </div>`;
}
