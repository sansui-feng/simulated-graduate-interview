import { h, link, modes } from './page-elements.js';

import {browserTimeZone,scheduleWeek} from '../03_服务适配/study-schedule.js';
const ZONE = 'Asia/Shanghai';
const weekdays = ['一', '二', '三', '四', '五', '六', '日'];
const formatDate = value => new Intl.DateTimeFormat('zh-CN', { timeZone: ZONE, month: 'short', day: 'numeric' }).format(value);

function dayKey(value = Date.now()) {
  const parts = new Intl.DateTimeFormat('en', {
    timeZone: ZONE, year: 'numeric', month: '2-digit', day: '2-digit'
  }).formatToParts(new Date(value));
  const get = type => parts.find(part => part.type === type).value;
  return [get('year'), get('month'), get('day')].join('-');
}

function weekStart(key = dayKey()) {
  const date = new Date(key + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() - (date.getUTCDay() + 6) % 7);
  return date.toISOString().slice(0, 10);
}

function dayOffset(key, offset) {
  const date = new Date(key + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

export function progress(records, settings={}, groups=[], now=Date.now()) {
  const zone=settings.schedule?.zone??browserTimeZone();const key=v=>scheduleWeek(v,zone).today;const today=key(now);
  const start = weekStart(today);
  const end = dayOffset(start, 7);
  const complete = records.filter(record => record.stage === 'complete' && record.completedAt);
  const byDay = new Map();
  for (const record of complete) {
    const day = key(record.completedAt);
    byDay.set(day, (byDay.get(day) ?? 0) + 1);
  }
  return {
    records,complete,byDay,today,start,
    weekSessions:new Set([
      ...complete.filter(r=>!r.groupId).map(r=>({id:r.sessionId??r.id,at:r.completedAt})),
      ...groups.filter(g=>g.size>1&&g.completed.length===g.size).map(g=>({id:g.id,at:Math.max(...g.completed.map(r=>r.completedAt))}))
    ].filter(s=>key(s.at)>=start&&key(s.at)<end).map(s=>s.id)).size,
    week: complete.filter(r => key(r.completedAt) >= start && key(r.completedAt) < end),
    month: complete.filter(r => key(r.completedAt).startsWith(today.slice(0, 7)))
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
  const number=data.weekSessions,total=settings.schedule?.slots.length;
  return `<section class="panel week-card" aria-label="本周目标"><div class="section-line"><h2>本周目标</h2>${link('调整','settings/plan','quiet-link')}</div>
  <p class="tally"><strong>${total===undefined?'尚未设置计划':!total?'计划已暂停':'完成 '+number+' / '+total+' 场'}</strong></p>
  <p class="small muted">${total ? '' : '本周已完成 '+number+' 场 · '}已练 ${data.week.length} 题</p>
  ${total?'<progress value="'+Math.min(number,total)+'" max="'+total+'" aria-label="本周练习进度"></progress>':''}
  ${weekDays(data)}</section>`;
}

export function recordList(records, empty) {
  if (!records.length) return `<p class="empty">${empty}</p>`;
  return `<ul class="record-list">${records.map(record => {
    const complete = record.stage === 'complete';
    const date = formatDate(complete ? record.completedAt : record.createdAt);
    const route = (complete ? 'review/' : 'session/') + record.id;
    return `<li><a href="#/${route}"><div><strong>${h(record.question.topic)}</strong><span>${modes[record.mode][0]} · ${date}</span></div><b>${complete ? '查看复盘' : '继续练习'} <span aria-hidden="true">→</span></b></a></li>`;
  }).join('')}</ul>`;
}
