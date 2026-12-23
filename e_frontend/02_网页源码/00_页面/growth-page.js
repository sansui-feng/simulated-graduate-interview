import { topicName } from '../03_服务适配/topic-catalog.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, modes, title } from './page-elements.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function growthPage(settings, route) {
  const growthTab = ['saved', 'month', 'groups'].includes(route) ? route : 'week';
  const groups = service.listGroups();
  const data = progress(service.list(), settings, groups);
  const saved = service.getReview().map(service.getQuestion).filter(Boolean);
  const month = data.today.slice(0, 7);
  const monthTopics = new Set(data.month.map(r => r.question.topic));
  const repeatCount = data.month.filter(r => data.complete.some(previous =>
    previous.question.question_id === r.question.question_id && previous.completedAt < r.completedAt)).length;
  return `${title('成长记录', '统计时区 · ' + h(data.zone))}
    <div class="growth-grid">${progressCard(data, settings)}<section class="panel growth-detail">
      <nav class="tabs" aria-label="回顾记录">${Object.entries({ week: '本周', month: '本月', groups: '场次', saved: '待重练' }).map(([key, name]) =>
        `<a href="#/growth/${key}" ${key === growthTab ? 'aria-current="page"' : ''}>${name}${key === 'saved' ? ` · ${saved.length}` : ''}</a>`).join('')}</nav>
      ${growthTab === 'week' ? `<h2>本周练习</h2><p class="muted">完成 ${data.weekSessions} 场 · 已练 ${data.week.length} 题 · 待重练 ${saved.length} 题</p>${recordList(data.week, '本周还没有完成记录。', data.zone)}` : ''}
      ${growthTab === 'month' ? `<h2>${month.slice(0, 4)} 年 ${Number(month.slice(5))} 月回顾</h2><p class="muted">已练 ${data.month.length} 题 · 覆盖 ${monthTopics.size} 个知识点 · 同题重练 ${repeatCount} 次</p>
        ${monthTopics.size ? `<div class="tags coverage">${[...monthTopics].map(topic => `<span>${h(topicName(topic))}</span>`).join('')}</div>` : ''}
        ${recordList(data.month, '本月还没有完成记录。', data.zone)}` : ''}
      ${growthTab === 'groups' ? `<h2>多题场次</h2>${groups.length ? `<ul class="record-list">${groups.map(group =>
        `<li><a href="#/group-review/${h(group.id)}"><div><strong>${modes[group.mode][0]} · ${group.completed.length}/${group.size} 题</strong>
        <span>${group.endedAt ? '已结束' : '进行中'}</span></div><b>${group.endedAt ? '整场复盘' : '查看本场'}</b></a></li>`).join('')}</ul>` :
        '<p class="empty">选择两题或以上的练习后，场次会显示在这里。</p>'}` : ''}
      ${growthTab === 'saved' ? `<h2>待重练清单</h2>${saved.length ? `<ul class="saved-list">${saved.map(q =>
        `<li><strong>${h(topicName(q.topic))}</strong><div class="actions">${button('重练', 'saved-repeat', 'button secondary', `data-id="${h(q.question_id)}"`)}${button('移除', 'saved-remove', 'text-button', `data-id="${h(q.question_id)}"`)}</div></li>`).join('')}</ul>` : '<p class="empty">复盘时可把想再练的题加入这里。</p>'}` : ''}
    </section></div>`;
}
