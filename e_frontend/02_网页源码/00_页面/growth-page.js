import { topicName } from '../03_服务适配/topic-catalog.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { doneIndex, coverage, typeSummary, bankFilterFromRoute, filterQuestions } from '../03_服务适配/question-progress.js';
import { button, h, modes, title } from './page-elements.js';
import { progress, progressCard, recordList } from './progress-panel.js';

const bankFilters = [['bank', '全部', 'all'], ['bank-done', '已做', 'done'], ['bank-undone', '未做', 'undone'], ['bank-mastered', '已掌握', 'mastered']];

function bankPanel(filter, done, mastered, review, zone) {
  const questions = service.listQuestions();
  const masteredSet = new Set(mastered);
  const reviewSet = new Set(review);
  const all = coverage(questions, done);
  const rows = typeSummary(questions, done);
  const visible = filterQuestions(questions, filter, { done, mastered: masteredSet });
  const date = new Intl.DateTimeFormat('zh-CN', { timeZone: zone, month: 'short', day: 'numeric' }).format;
  const counts = { all: all.total, done: all.done, undone: all.undone, mastered: masteredSet.size };
  return `<h2>题库进度</h2>
    <p class="muted">共 ${all.total} 题 · 已做 ${all.done} 题 · 未做 ${all.undone} 题 · 已掌握 ${masteredSet.size} 题 · 待重练 ${reviewSet.size} 题</p>
    <div class="tags coverage">${rows.map(row => `<span>${h(row.type)} 已做 ${row.done} / 未做 ${row.undone}</span>`).join('')}</div>
    <nav class="tabs bank-filters" aria-label="筛选题目">${bankFilters.map(([key, name, value]) =>
      `<a href="#/growth/${key}" ${value === filter ? 'aria-current="page"' : ''}>${name} · ${counts[value]}</a>`).join('')}</nav>
    <p class="small muted">走完一轮（初答 → 追问 → 重答 → 反馈）才算已做。标记为“掌握”的题不会被随机和专题抽题抽到，可随时取消；指定题号或重练不受影响。</p>
    ${visible.length ? `<ul class="saved-list bank-list">${visible.map(q => {
      const id = q.question_id;
      const rec = done.get(id);
      const status = rec ? `已做 ${rec.attempts} 次 · 最近 ${date(rec.lastCompletedAt)}` : '未做';
      const isMastered = masteredSet.has(id);
      const isReview = reviewSet.has(id);
      return `<li class="bank-item"><div><strong>${h(id)} · ${h(topicName(q.topic))}</strong>
        <span class="small muted">${h(q.type)} · ${q.language === 'zh' ? '中文' : '英文'} · ${h(status)}${isMastered ? ' · 已掌握' : ''}</span></div>
        <div class="actions">${button(isMastered ? '已掌握' : '掌握', 'mastered-toggle', 'button secondary', `data-id="${h(id)}" aria-pressed="${isMastered}"`)}
        ${button(isReview ? '已加入待重练' : '待重练', 'save-review', 'button secondary', `data-id="${h(id)}" aria-pressed="${isReview}"`)}</div></li>`;
    }).join('')}</ul>` : '<p class="empty">这个筛选下还没有题目。</p>'}`;
}

export function growthPage(settings, route) {
  const isBank = String(route ?? '').startsWith('bank');
  const growthTab = isBank ? 'bank' : ['saved', 'month', 'groups'].includes(route) ? route : 'week';
  const bankFilter = isBank ? bankFilterFromRoute(route) : 'all';
  const groups = service.listGroups();
  const data = progress(service.list(), settings, groups);
  const saved = service.getReview().map(service.getQuestion).filter(Boolean);
  const month = data.today.slice(0, 7);
  const monthTopics = new Set(data.month.map(r => r.question.topic));
  const repeatCount = data.month.filter(r => data.complete.some(previous =>
    previous.question.question_id === r.question.question_id && previous.completedAt < r.completedAt)).length;
  return `${title('成长记录', '统计时区 · ' + h(data.zone))}
    <div class="growth-grid">${progressCard(data, settings)}<section class="panel growth-detail">
      <nav class="tabs" aria-label="回顾记录">${Object.entries({ week: '本周', month: '本月', groups: '场次', saved: '待重练', bank: '题库进度' }).map(([key, name]) =>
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
      ${growthTab === 'bank' ? bankPanel(bankFilter, doneIndex(data.records), service.getMastered(), service.getReview(), data.zone) : ''}
    </section></div>`;
}
