import { scheduleRows } from '../00_页面/schedule-panel.js';
import { button, h } from '../00_页面/page-elements.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { defaultSlot, maxWeeklySessions, occurrenceLabel, scheduleCalendar } from '../03_服务适配/study-schedule.js';

function editedSlots(form) {
  return [...form.querySelectorAll('[data-slot]')].map(row => ({
    id: row.dataset.slot,
    weekday: Number(row.querySelector('[name="weekday"]').value),
    time: row.querySelector('[name="time"]').value,
    questionCount: row.querySelector('[name="questionCount"]').value,
    reminder: row.querySelector('[name="reminder"]').checked
  }));
}

function writeSlots(form, slots) {
  form.elements.slotCount.value = slots.length;
  form.querySelector('#schedule-slots').innerHTML = scheduleRows(slots);
}

export function bindScheduleFlow(app, view) {
  const { navigate, showError } = view;
  const dismissed = new Set();

  function refresh() {
    const region = app.querySelector('#practice-reminder');
    if (!region) return;
    const overview = service.getScheduleOverview();
    const next = overview?.due.find(slot => !dismissed.has(slot.key));
    if (!next) {
      region.hidden = true;
      region.replaceChildren();
      delete region.dataset.key;
      return;
    }
    if (region.dataset.key === next.key) return;
    region.dataset.key = next.key;
    region.innerHTML = `<div><strong>练习时间到了</strong><p class="small">${h(occurrenceLabel(next, overview.zone))} · ${next.questionCount} 题</p></div>
      <div class="actions">${button('开始本场', 'start-planned', 'button primary', `data-id="${h(next.id)}" data-week="${h(next.week)}"`)}
        ${button('稍后', 'dismiss-reminder', 'button secondary')}</div>`;
    region.hidden = false;
  }

  app.addEventListener('change', event => {
    const field = event.target;
    if (field.name !== 'slotCount' || field.form?.dataset.form !== 'schedule') return;
    const slots = editedSlots(field.form);
    const count = Number(field.value);
    if (!Number.isInteger(count) || count < 0 || count > maxWeeklySessions) return;
    while (slots.length < count) slots.push(defaultSlot(slots.length));
    writeSlots(field.form, slots.slice(0, count));
  });

  app.addEventListener('submit', event => {
    const form = event.target;
    if (form.dataset.form !== 'schedule') return;
    event.preventDefault();
    try {
      const slots = editedSlots(form).map(slot => ({
        ...slot, questionCount: /^[0-9]+$/.test(slot.questionCount) ? Number(slot.questionCount) : NaN
      }));
      const schedule = service.saveSchedule(slots, form.dataset.zone);
      form.querySelector('[data-action="download-calendar"]').disabled = !schedule.slots.some(slot => slot.reminder);
      form.querySelector('#schedule-status').textContent = schedule.slots.length ? '练习计划已保存。' : '练习计划已暂停。';
      refresh();
    } catch (error) {
      form.querySelector('#schedule-status').textContent = error.message;
    }
  });

  app.addEventListener('click', async event => {
    const control = event.target.closest('[data-action]');
    const { action, id, week } = control?.dataset ?? {};
    if (action === 'remove-slot') {
      const form = control.form;
      const slots = editedSlots(form).filter(slot => slot.id !== control.closest('[data-slot]').dataset.slot);
      writeSlots(form, slots);
      form.elements.slotCount.focus();
    } else if (action === 'download-calendar') {
      const schedule = service.getSettings().schedule;
      if (!schedule?.slots.some(slot => slot.reminder)) return;
      const url = URL.createObjectURL(new Blob([scheduleCalendar(schedule)], { type: 'text/calendar;charset=utf-8' }));
      const download = document.createElement('a');
      download.href = url;
      download.download = '经金面试陪练-练习提醒.ics';
      download.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      app.querySelector('#schedule-status').textContent = '日历文件已生成，打开文件即可导入提醒。';
    } else if (action === 'start-planned') {
      control.disabled = true;
      try {
        const start = () => service.startPlanned(id, week);
        const route = navigator.locks ? await navigator.locks.request('lingnan-interview-study-start', start) : await start();
        if (control.isConnected) navigate(route);
      } catch (error) {
        if (control.isConnected) {
          control.disabled = false;
          showError(error);
        }
      }
    } else if (action === 'dismiss-reminder') {
      dismissed.add(control.closest('#practice-reminder').dataset.key);
      refresh();
      app.querySelector('#main').focus();
    }
  });

  let timer;
  function stop() { clearInterval(timer); }
  function watch() {
    stop();
    refresh();
    timer = setInterval(refresh, 15000);
  }
  document.addEventListener('visibilitychange', refresh);
  window.addEventListener('storage', refresh);
  window.addEventListener('pagehide', stop);
  window.addEventListener('pageshow', watch);
  watch();

  return { refresh };
}
