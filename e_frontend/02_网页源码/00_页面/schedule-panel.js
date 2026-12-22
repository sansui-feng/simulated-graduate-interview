import { browserTimeZone, defaultSlot, occurrenceLabel, questionCounts, weekdays } from '../03_服务适配/study-schedule.js';
import { button, h, link, option } from './page-elements.js';

export function scheduleRows(slots) {
  return slots.map((slot, index) => `<fieldset class="schedule-slot" data-slot="${h(slot.id)}">
    <legend>第 ${index + 1} 场</legend>
    <label>星期 <select name="weekday">${[1, 2, 3, 4, 5, 6, 0].map(value =>
      option(String(value), weekdays[value], String(slot.weekday))).join('')}</select></label>
    <label>时间 <input type="time" name="time" value="${h(slot.time)}" required></label>
    <label>题量 <select name="questionCount">${questionCounts.map(value =>
      option(String(value), value + ' 题', String(slot.questionCount))).join('')}</select></label>
    <label class="check"><input type="checkbox" name="reminder" ${slot.reminder ? 'checked' : ''}>提醒</label>
    ${button('移除', 'remove-slot', 'text-button', `aria-label="移除第 ${index + 1} 场"`)}
  </fieldset>`).join('');
}

export function scheduleSettings(settings) {
  const slots = settings.schedule?.slots ?? Array.from({length:Math.min(7,Math.max(0,Number(settings.weekly) || 0))},(_,i)=>defaultSlot(i));
  const zone = settings.schedule?.zone ?? browserTimeZone();
  return `<form id="practice-plan" class="panel form-panel schedule-editor" data-form="schedule" data-zone="${h(zone)}">
    <h2 tabindex="-1">每周练习计划</h2>
    <p class="muted small">计划时区 · ${h(zone)}。可选择时段、每场题量和提醒。</p>
    ${settings.rhythm && !settings.schedule ? `<p class="muted small">原练习安排 · ${h(settings.rhythm)}</p>` : ''}
    <label class="schedule-count">每周目标（场） <select name="slotCount" aria-controls="schedule-slots">
      ${Array.from({ length: 8 }, (_, count) => option(String(count), count ? count + ' 场' : '暂停练习计划', String(slots.length))).join('')}
    </select></label>
    <div id="schedule-slots">${scheduleRows(slots)}</div>
    <div id="schedule-status" role="status" class="small"></div>
    <div class="actions schedule-actions"><button type="submit" class="button primary">保存练习计划</button>
      ${button('下载系统日历提醒', 'download-calendar', 'button secondary', settings.schedule?.slots.some(slot => slot.reminder) ? '' : 'disabled')}</div>
    <p class="muted small">日历文件包含接下来 52 周的提醒。导入系统日历后，关闭网页也会按日历设置提醒。</p>
  </form>`;
}

export function planCard(overview) {
  if (!overview?.next) return `<section class="panel study-plan"><div><h2>练习计划</h2>
    <p class="muted">设置每周的时间和题量，到了时间从首页开始。</p></div>
    ${link('设置练习提醒', 'settings/plan')}</section>`;
  const { next, zone, completed, total } = overview;
  const text = next.route ? '继续本场' : next.start <= Date.now() ? '开始本场' : '提前开始';
  return `<section class="panel study-plan">
    <div><p class="overline">本周计划内完成 ${completed} / ${total} 场</p><h2>${next.route ? '进行中的计划练习' : '下一场计划练习'}</h2>
      <p class="muted">${h(occurrenceLabel(next, zone))} · ${next.questionCount} 题</p></div>
    <div class="actions">${button(text, 'start-planned', 'button primary', `data-id="${h(next.id)}" data-week="${h(next.week)}"`)}
      ${link('调整时间', 'settings/plan')}</div>
  </section>`;
}
