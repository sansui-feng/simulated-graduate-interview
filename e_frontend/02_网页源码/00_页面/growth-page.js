import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, title } from './page-elements.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function growthPage(settings, route) {
  const growthTab = route === 'saved' || route === 'month' ? route : 'week';
  const data = progress(service.list());
  const saved = service.getReview().map(service.getQuestion).filter(Boolean);
  const month = data.today.slice(0, 7);
  const monthTopics = new Set(data.month.map(r => r.question.topic));
  const repeatCount = data.month.filter(r => data.complete.some(previous =>
    previous.question.question_id === r.question.question_id && previous.completedAt < r.completedAt)).length;
  return `${title('成长记录', '按北京时间统计已完成的练习，记录保存在本浏览器。')}
    <div class="growth-grid">${progressCard(data, settings)}<section class="panel growth-detail">
      <nav class="tabs" aria-label="回顾记录">${Object.entries({ week: '本周', month: '本月', saved: '待重练' }).map(([key, name]) =>
        `<a href="#/growth/${key}" ${key === growthTab ? 'aria-current="page"' : ''}>${name}${key === 'saved' ? ` · ${saved.length}` : ''}</a>`).join('')}</nav>
      ${growthTab === 'week' ? `<h2>本周练习</h2><p class="muted">完成 ${data.week.length} 轮 · 待重练 ${saved.length} 题</p>${recordList(data.week, '本周还没有完成记录。')}` : ''}
      ${growthTab === 'month' ? `<h2>${month.slice(0, 4)} 年 ${Number(month.slice(5))} 月回顾</h2><p class="muted">完成 ${data.month.length} 轮 · 覆盖 ${monthTopics.size} 个知识点 · 同题重练 ${repeatCount} 轮</p>
        ${monthTopics.size ? `<div class="tags coverage">${[...monthTopics].map(topic => `<span>${h(topic)}</span>`).join('')}</div>` : ''}
        ${recordList(data.month, '本月还没有完成记录。')}` : ''}
      ${growthTab === 'saved' ? `<h2>待重练清单</h2>${saved.length ? `<ul class="saved-list">${saved.map(q =>
        `<li><strong>${h(q.topic)}</strong><div class="actions">${button('重练', 'saved-repeat', 'button secondary', `data-id="${h(q.question_id)}"`)}${button('移除', 'saved-remove', 'text-button', `data-id="${h(q.question_id)}"`)}</div></li>`).join('')}</ul>` : '<p class="empty">复盘时可把想再练的题加入这里。</p>'}` : ''}
    </section></div>`;
}
