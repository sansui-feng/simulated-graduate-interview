import { coachLabel, recordCoach } from '../03_服务适配/coach-label.js';
import { topicName } from '../03_服务适配/topic-catalog.js';
import { h, link, modes } from './page-elements.js';
import { offsetWeek, scheduleWeek } from '../03_服务适配/study-schedule.js';

const ZONE = 'Asia/Shanghai';
const weekdays = ['一', '二', '三', '四', '五', '六', '日'];

function dayOffset(key, offset) {
  const date = new Date(key + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

export function progress(records, settings, groups, now = Date.now()) {
  const zone = settings.schedule?.zone ?? ZONE;
  const { today, week: start } = scheduleWeek(now, zone);
  const end = offsetWeek(start, 1);
  const dayKey = value => scheduleWeek(value, zone).today;
  const inWeek = date => date >= start && date < end;
  const complete = records.filter(record => record.stage === 'complete' && record.completedAt);
  const byDay = new Map();
  const week = [];
  const sessions = new Set();
  for (const record of complete) {
    const day = dayKey(record.completedAt);
    byDay.set(day, (byDay.get(day) ?? 0) + 1);
    if (!inWeek(day)) continue;
    week.push(record);
    if (!record.groupId) sessions.add(record.sessionId ?? record.id);
  }
  for (const group of groups) {
    if (group.size <= 1 || group.completed.length !== group.size) continue;
    const finishedAt = Math.max(...group.completed.map(record => record.completedAt ?? 0));
    if (finishedAt && inWeek(dayKey(finishedAt))) sessions.add(group.id);
  }
  return {
    records, complete, byDay, today, start, zone, week, weekSessions: sessions.size,
    month: complete.filter(r => dayKey(r.completedAt).startsWith(today.slice(0, 7)))
  };
}

function weekDays(data) {
  return `<div class="week-days">${weekdays.map((name, offset) => {
    const day = dayOffset(data.start, offset);
    const count = data.byDay.get(day) ?? 0;
    return `<div class="day ${count ? 'done' : ''} ${day === data.today ? 'today' : ''}" title="${day} · 完成 ${count} 题"><span>${name}</span><span class="day-mark" aria-label="${day} 完成 ${count} 题">${count ? '✓' : Number(day.slice(-2))}</span></div>`;
  }).join('')}</div>`;
}

export function progressCard(data, settings) {
  const goal = settings.schedule?.slots.length;
  const number = data.weekSessions;
  return `<section class="panel week-card" aria-label="本周目标">
    <div class="section-line"><h2>本周目标</h2>${link('调整计划', 'settings/plan', 'quiet-link')}</div>
    <p class="tally">完成 <strong>${number}</strong><span>${goal ? ` / ${goal}` : ''} 场</span></p>
    <p class="week-question-count">已练 ${data.week.length} 题</p>
    ${goal ? `<progress value="${Math.min(number, goal)}" max="${goal}" aria-label="本周练习进度"></progress>` : ''}
    ${weekDays(data)}
    <p class="small muted">${goal ? (number >= goal ? '已达成本周目标。' : `距周目标还差 ${goal - number} 场。`) : goal === 0 ? '练习计划已暂停。' : '设置计划后可查看周目标。'}</p>
  </section>`;
}

export function recordList(records, empty, zone = ZONE) {
  if (!records.length) return `<p class="empty">${empty}</p>`;
  const formatDate = new Intl.DateTimeFormat('zh-CN', { timeZone: zone, month: 'short', day: 'numeric' }).format;
  return `<ul class="record-list">${records.map(record => {
    const complete = record.stage === 'complete';
    const date = formatDate(complete ? record.completedAt : record.createdAt);
    const route = (complete ? 'review/' : 'session/') + record.id;
    const provider = record.providerMode == null ? '规则演示' :
      complete ? coachLabel(recordCoach(record, 'revision', true)) : record.followup ? coachLabel(recordCoach(record, 'initial', true)) : '';
    const originInitial = complete && record.providerMode != null
      ? coachLabel(recordCoach(record, 'initial', true)) : provider;
    const provenance = complete && originInitial !== provider ? '追问：' + originInitial + '；反馈：' + provider : provider;
    return `<li><a href="#/${route}"><div><strong>${h(topicName(record.question.topic))}</strong><span>${modes[record.mode][0]} · ${date}${provenance ? ' · ' + h(provenance) : ''}</span></div><b>${complete ? '查看复盘' : '继续练习'} <span aria-hidden="true">→</span></b></a></li>`;
  }).join('')}</ul>`;
}
