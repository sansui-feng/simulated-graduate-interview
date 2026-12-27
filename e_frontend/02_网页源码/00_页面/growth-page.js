import { questionBankProgress } from './question-bank-progress.js';
import { topicName } from '../03_服务适配/topic-catalog.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { reviewQueue } from '../03_服务适配/review-routine.js';
import { h, link, modes, title } from './page-elements.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function growthPage(settings, route, filters) {
  const growthTab = ['month', 'groups', 'question-bank'].includes(route) ? route : 'week';
  const groups = service.listGroups();
  const data = progress(service.list(), settings, groups);
  const saved = reviewQueue();
  const month = data.today.slice(0, 7);
  const monthTopics = new Set(data.month.map(r => r.question.topic));
  const repeatCount = data.month.filter(r => data.complete.some(previous =>
    previous.question.question_id === r.question.question_id && previous.completedAt < r.completedAt)).length;
  return `${title('成长记录', '统计时区 · ' + h(data.zone))}
    <div class="${growthTab === 'question-bank' ? 'bank-growth' : 'growth-grid'}">${growthTab === 'question-bank' ? '' : progressCard(data, settings)}<section class="panel growth-detail">
      <nav class="tabs" aria-label="回顾记录">${Object.entries({ week: '本周', month: '本月', groups: '场次', 'question-bank': '题库进度' }).map(([key, name]) =>
        `<a href="#/growth/${key}" ${key === growthTab ? 'aria-current="page"' : ''}>${name}</a>`).join('')}${link('待重练 · ' + saved.length, 'review', 'quiet-link')}</nav>
      ${growthTab === 'question-bank' ? questionBankProgress(filters) : ''}
      ${growthTab === 'week' ? `<h2>本周练习</h2><p class="muted">完成 ${data.weekSessions} 场 · 已练 ${data.week.length} 题 · 待重练 ${saved.length} 题</p>${recordList(data.week, '本周还没有完成记录。', data.zone)}` : ''}
      ${growthTab === 'month' ? `<h2>${month.slice(0, 4)} 年 ${Number(month.slice(5))} 月回顾</h2><p class="muted">已练 ${data.month.length} 题 · 覆盖 ${monthTopics.size} 个知识点 · 同题重练 ${repeatCount} 次</p>
        ${monthTopics.size ? `<div class="tags coverage">${[...monthTopics].map(topic => `<span>${h(topicName(topic))}</span>`).join('')}</div>` : ''}
        ${recordList(data.month, '本月还没有完成记录。', data.zone)}` : ''}
      ${growthTab === 'groups' ? `<h2>多题场次</h2>${groups.length ? `<ul class="record-list">${groups.map(group =>
        `<li><a href="#/group-review/${h(group.id)}"><div><strong>${modes[group.mode][0]} · ${group.completed.length}/${group.size} 题</strong>
        <span>${group.endedAt ? '已结束' : '进行中'}</span></div><b>${group.endedAt ? '整场复盘' : '查看本场'}</b></a></li>`).join('')}</ul>` :
        '<p class="empty">选择两题或以上的练习后，场次会显示在这里。</p>'}` : ''}
    </section></div>`;
}
