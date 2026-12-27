import { reviewKey, reviewQueue } from '../03_服务适配/review-routine.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, link, modes, sectionNav, title } from './page-elements.js';
import { recordList } from './progress-panel.js';

export function groupReviewPage(group) {
  if (!group) return title('找不到这场练习', '场次记录保存在创建它的浏览器。') + link('返回首页', '');
  const { id, completed, size, mode, records, endedAt } = group;
  const complete = completed.length === size;
  const chapters = [...new Set(completed.map(record => service.getChapter(record.question.question_id)?.title).filter(Boolean))];
  const suggestions = [...new Set(completed.map(record => record.gap).filter(Boolean))];
  const saved = new Set(reviewQueue().map(entry => reviewKey(entry.questionId, entry.track)));
  const toReview = completed.filter(record => saved.has(reviewKey(record.question.question_id, record.interviewTrack)));
  const active = records.at(-1);
  const attrs = `data-id="${h(id)}"`;
  return `${link('← 练习首页', '', 'back-link')}
    ${title(complete || endedAt ? '整场复盘' : '本场练习', `${modes[mode][0]} · 已完成 ${completed.length}/${size} 题`)}
    ${sectionNav([['group-summary', '本场小结'], ['group-answers', '逐题复盘'], ['group-retry', '待重练']])}
    <div class="group-summary jump-target" id="group-summary" tabindex="-1">
      <section class="panel response"><h2>覆盖章节</h2>
        ${chapters.length ? `<div class="tags coverage">${chapters.map(chapter => `<span>${h(chapter)}</span>`).join('')}</div>` : '<p class="muted">完成一题后显示章节。</p>'}
      </section>
      <section class="panel response"><h2>下次练习重点</h2>
        ${suggestions.length ? `<ul class="review-points">${suggestions.map(item => `<li>${h(item)}</li>`).join('')}</ul>` : '<p class="muted">完成一题后显示改进建议。</p>'}
      </section>
    </div>
    ${group.summary ? `<section id="weakness-summary" class="panel response"><h2>本场薄弱点</h2><p>${h(group.summary.summary_text)}</p></section>` : ''}
    <section class="panel response jump-target" id="group-answers" tabindex="-1"><h2>逐题复盘</h2>${recordList(completed, '本场暂无已完成题目。')}</section>
    <section class="panel response jump-target" id="group-retry" tabindex="-1"><h2>本场待重练 · ${toReview.length} 题</h2>${recordList(toReview, '可以在单题复盘中安排重练日期。')}</section>
    <div class="actions">
      ${!endedAt && !complete ? `${active.stage === 'complete' ? button('继续本场', 'next-in-group', 'button primary', attrs) :
        link('继续第 ' + records.length + ' 题', 'session/' + active.id, 'button primary')}
        ${button('结束本场并保留已完成题目', 'end-group', 'button secondary', attrs)}` : ''}
      ${link('查看成长记录', 'growth/groups')}
    </div>`;
}
