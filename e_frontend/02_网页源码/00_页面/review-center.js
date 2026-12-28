import { practiceService as service } from '../03_服务适配/practice-service.js';
import { improvementFor, reviewDate, reviewKey, reviewQueue, reviewState, reviewToday, routineActivity } from '../03_服务适配/review-routine.js';
import { topicName } from '../03_服务适配/topic-catalog.js';
import { label } from './interview-track.js';
import { button, h, link, modes, title } from './page-elements.js';
import { recordList } from './progress-panel.js';
import { historyWindows } from './review-history-window.js';

const attr = (name, value) => 'data-' + name + '="' + h(value ?? '') + '"';

export function scheduleForm({ questionId, track, sourceId, due }, today) {
  return `<form class="review-schedule-form" data-form="review-schedule" ${attr('question', questionId)} ${attr('track', track)} ${attr('source', sourceId)}>
    <label>重练日期 <input name="due" type="date" value="${h(due || reviewDate(today, 1))}" required></label>
    <div class="actions">
      ${[[1, '明天'], [3, '三天后'], [7, '一周后']].map(([days, name]) =>
        button(name, 'review-date', 'button secondary', attr('date', reviewDate(today, days)))).join('')}
      <button class="button primary" type="submit">保存安排</button>
    </div>
  </form>`;
}

export function reviewSchedule(record) {
  const questionId = record.question.question_id;
  const track = record.interviewTrack;
  const state = reviewState();
  const entry = reviewQueue(state).find(item => reviewKey(item.questionId, item.track) === reviewKey(questionId, track));
  const today = reviewToday(service.getSettings().schedule?.zone);
  return `<details class="review-schedule"><summary>${entry ? '调整重练日期 · ' + h(entry.due) : '加入待重练'}</summary>
    ${scheduleForm({ questionId, track, sourceId: record.id, due: entry?.due }, today)}
    <p class="small" role="status" data-schedule-status></p>
  </details>`;
}

export function previousReview(record) {
  const previous = service.get(reviewState().attempts[record.id]?.sourceId);
  if (previous?.stage !== 'complete') return '';
  return `<section class="panel response review-comparison" aria-labelledby="review-comparison-title">
    <h2 id="review-comparison-title">和上次怎么答的比一比</h2>
    <div class="review-comparison-grid">
      <div><h3>上次重答 · ${label(previous.interviewTrack)}</h3><p class="answer-copy">${h(previous.answers.revision?.text)}</p></div>
      <div><h3>本次重答 · ${label(record.interviewTrack)}</h3><p class="answer-copy">${h(record.answers.revision?.text)}</p></div>
    </div>
    ${link('查看上次完整复盘', 'review/' + h(previous.id), 'quiet-link')}
  </section>`;
}

function repeatButton(entry) {
  const ongoing = entry.attemptId && service.get(entry.attemptId);
  return button(ongoing && ongoing.stage !== 'abandoned' ? '继续重练' : '重练这题',
    'queued-repeat', 'button primary', attr('id', reviewKey(entry.questionId, entry.track)));
}

function reviewCard(entry, today) {
  const source = service.get(entry.sourceId);
  const question = service.getQuestion(entry.questionId);
  const dateLabel = entry.due < today ? '已到期' : entry.due === today ? '今天可重练' : '计划重练';
  const key = reviewKey(entry.questionId, entry.track);
  return `<li class="panel review-queue-card">
    <p class="small muted">${h(entry.questionId)} · ${label(entry.track)} · ${dateLabel} ${h(entry.due)}</p>
    <h3>${h(topicName((question ?? source?.question)?.topic ?? entry.questionId))}</h3>
    ${source && improvementFor(source) ? `<p>上次改进建议：${h(improvementFor(source))}</p>` : ''}
    ${!entry.track && question ? `<label class="review-track-choice">重练方向
      <select data-legacy-track aria-label="重练方向"><option value="">请选择</option><option value="professional">专硕</option><option value="academic">学硕</option></select></label>` : ''}
    <div class="actions">
      ${question ? repeatButton(entry) : '<p class="small muted">当前题库无法重练这道题。</p>'}
      ${source ? link('查看上次复盘', 'review/' + h(source.id), 'quiet-link') : ''}
      ${button('移除安排', 'queue-remove', 'text-button', attr('id', key))}
    </div>
    <details class="review-schedule"><summary>改期</summary>${scheduleForm(entry, today)}<p class="small" role="status" data-schedule-status></p></details>
  </li>`;
}

export function reviewCenter(settings, history, pages) {
  const zone = settings.schedule?.zone ?? 'Asia/Shanghai';
  const today = reviewToday(zone);
  const queue = reviewQueue();
  const due = queue.filter(entry => entry.due <= today);
  const later = queue.filter(entry => entry.due > today);
  const all = history ? service.list() : [];
  const stopped=all.filter(r=>r.stage==='abandoned' && (r.answers?.initial?.text||r.answers?.revision?.text));
  const listing = history && historyWindows(
    all.filter(record => record.stage === 'complete'),
    service.listGroups().filter(group => group.endedAt || group.completed.length === group.size), pages, stopped);
  const stoppedHTML=stopped.length?'<section class="panel response" data-stopped-answers><h2>已结束的未完成练习</h2><p>仅保存作答，不计入完成进度。</p>'+listing.stopped.map(r=>
    '<details><summary>'+h(r.question.question_id)+' · '+h(topicName(r.question.topic))+'</summary>'+
    ['initial','revision'].filter(k=>r.answers[k]?.text).map(k=>'<p><strong>'+(k==='initial'?'初答：':'重答：')+'</strong>'+h(r.answers[k].text)+'</p>').join('')+'</details>').join('')+listing.stoppedNav+'</section>':'';
  return `${title('复盘', history ? '回看单题和整场练习。' : `今天可重练 ${due.length} 题`)}
    <nav class="tabs review-tabs" aria-label="复盘导航">
      <a href="#/review" ${history ? '' : 'aria-current="page"'}>待重练</a>
      <a href="#/review/history" ${history ? 'aria-current="page"' : ''}>练习历史</a>
    </nav>
    ${history ? `<div class="review-history">
      <section class="panel response"><h2>整场复盘</h2>
        ${listing.groups.length ? `<ul class="record-list">${listing.groups.map(group =>
          `<li><a href="#/group-review/${h(group.id)}"><div><strong>${h(modes[group.mode]?.[0] ?? '练习')} · ${group.completed.length}/${group.size} 题</strong><span>${h(new Intl.DateTimeFormat('zh-CN', { timeZone: zone, dateStyle: 'medium' }).format(group.endedAt ?? group.createdAt))}</span></div><b>查看整场复盘 →</b></a></li>`).join('')}</ul>` : '<p class="empty">完成多题场次后可在这里回看。</p>'}
        ${listing.groupNav}
      </section>
      <section class="panel response"><h2>逐题复盘</h2>${recordList(listing.records, '完成一道题后可在这里回看。', zone)}${listing.recordNav}</section>
      ${stoppedHTML}
    </div>` : `<section><h2>今天可重练</h2>
      ${due.length ? `<ul class="review-queue">${due.map(entry => reviewCard(entry, today)).join('')}</ul>` : '<p class="empty">今天没有到期题。可以从练习复盘安排下一次重练。</p>'}
    </section>
    ${later.length ? `<section class="review-upcoming"><h2>之后的安排</h2><ul class="review-queue">${later.map(entry => reviewCard(entry, today)).join('')}</ul></section>` : ''}`}`;
}

export function routineCard(data, settings, groups) {
  const state = reviewState();
  const { newToday, reviewTodayDone, firstReviewToday, seen } = routineActivity(data.complete, data.today, data.zone, state.attempts);
  const mastered = service.getMastered();
  const due = reviewQueue(state).filter(entry => entry.due <= data.today && service.getQuestion(entry.questionId));
  const recent = data.complete[0];
  const group = groups.find(item => item.endedAt || item.completed.length === item.size);
  const showGroup = group && (!recent || (group.endedAt ?? group.createdAt) >= recent.completedAt);
  const goal = settings.schedule?.slots.length;
  return `<section class="panel routine-card" aria-labelledby="routine-title">
    <div class="section-line"><h2 id="routine-title">今天练什么</h2>${link('打开复盘 →', 'review', 'quiet-link')}</div>
    <div class="routine-tasks">
      <div><h3>练一道新题</h3>${newToday ? '<p class="task-done">✓ 今日已完成</p>' : service.listQuestions().every(question => seen.has(question.question_id) || mastered.has(question.question_id))
        ? '<p class="small muted">暂无可抽取的新题，可以复练旧题。</p>' : button('开始新题', 'task-new', 'button secondary')}</div>
      <div><h3>复练一道旧题</h3><p class="small muted">今天可重练 ${due.length} 题</p>
        ${reviewTodayDone ? '<p class="task-done">✓ 今日已完成</p>' : due[0]?.track ? repeatButton(due[0]) :
          link(due.length ? '选择方向后重练' : '查看重练安排', 'review', 'button secondary')}</div>
    </div>
    ${firstReviewToday ? '<p class="routine-milestone">完成了第一次复练。回看两次答法，找一个已经讲得更清楚的地方。</p>' : ''}
    ${goal && data.weekSessions >= goal ? '<p class="routine-milestone">本周练习目标已达成。</p>' : ''}
    ${group || recent ? `<div class="routine-recent">${showGroup ? link('查看最近一场复盘', 'group-review/' + h(group.id), 'quiet-link') :
      link('查看最近一题复盘', 'review/' + h(recent.id), 'quiet-link')}</div>` : ''}
  </section>`;
}
