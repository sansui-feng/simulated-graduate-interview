export const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
export const maxQuestionsPerSession = 5;
export const validQuestionCount = count => Number.isInteger(count) && count >= 1 && count <= maxQuestionsPerSession;
export const browserTimeZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
export const maxWeeklySessions = 7;
const day = 24 * 60 * 60 * 1000;
const wallClocks = new Map();
const weekdayOrder = [1, 3, 6, 2, 4, 5, 0];

export function defaultSlot(index) {
  return { id: crypto.randomUUID(), weekday: weekdayOrder[index], time: index === 2 ? '10:00' : '20:30',
    questionCount: index === 2 ? 1 : 2, reminder: true, sequence: 0 };
}

export function scheduleDraft(settings) {
  if (settings.schedule) return settings.schedule;
  const legacyGoal = Number(settings.weekly);
  const count = Number.isInteger(legacyGoal) && legacyGoal >= 1 && legacyGoal <= maxWeeklySessions ? legacyGoal : 3;
  return { slots: Array.from({ length: count }, (_, index) => defaultSlot(index)), zone: browserTimeZone() };
}

function wallClock(zone) {
  if (!wallClocks.has(zone)) {
    wallClocks.set(zone, new Intl.DateTimeFormat('en-GB-u-ca-gregory-nu-latn', {
      timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
    }));
  }
  return wallClocks.get(zone);
}

function asWallTime(value, zone) {
  const parts = Object.fromEntries(wallClock(zone).formatToParts(value).map(part => [part.type, part.value]));
  return Date.parse(parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute + ':' + parts.second + 'Z');
}

export function validateSchedule(slots, zone) {
  if (!Array.isArray(slots) || slots.length > maxWeeklySessions || typeof zone !== 'string' || !zone) {
    throw new Error('请设置 0 至 7 个练习时段。');
  }
  wallClock(zone);
  const ids = new Set();
  const times = new Set();
  for (const slot of slots) {
    if (!slot || typeof slot.id !== 'string' || !/^[a-z0-9-]{1,80}$/i.test(slot.id) ||
        !Number.isInteger(slot.weekday) || slot.weekday < 0 || slot.weekday > 6 ||
        !/^([01]\d|2[0-3]):[0-5]\d$/.test(slot.time)) {
      throw new Error('请检查每个时段的星期、时刻和题量。');
    }
    if (!validQuestionCount(slot.questionCount)) throw new Error('请填写有效的正整数题量，超出时请减少题量。');
    const time = slot.weekday + '/' + slot.time;
    if (ids.has(slot.id) || times.has(time)) throw new Error('同一天同一时刻只安排一场练习。');
    ids.add(slot.id);
    times.add(time);
  }
}

const isoDate = time => new Date(time).toISOString().slice(0, 10);
const startOf = date => Date.parse(date + 'T00:00:00Z');

export function scheduleWeek(value, zone) {
  const today = isoDate(asWallTime(value, zone));
  const start = startOf(today);
  return { today, week: isoDate(start - (new Date(start).getUTCDay() + 6) % 7 * day) };
}

export function offsetWeek(week, offset) {
  return isoDate(startOf(week) + offset * 7 * day);
}

function localTimestamp(date, time, zone) {
  const desired = Date.parse(date + 'T' + time + ':00Z');
  const offsets = [-day, 0, day].map(offset => {
    const probe = desired + offset;
    return asWallTime(probe, zone) - probe;
  });
  const candidates = offsets.map(offset => desired - offset).sort((a, b) => a - b);
  const exact = candidates.find(value => asWallTime(value, zone) === desired);
  return exact ?? candidates.find(value => asWallTime(value, zone) > desired) ?? candidates.at(-1);
}

export function slotOccurrence(slot, week, zone) {
  const date = isoDate(startOf(week) + (slot.weekday + 6) % 7 * day);
  return {
    ...slot, week, date, start: localTimestamp(date, slot.time, zone),
    key: slot.id + '@' + week
  };
}

export function occurrenceLabel(occurrence, zone) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: zone, month: 'short', day: 'numeric', weekday: 'short',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
  }).format(occurrence.start);
}

const icsTime = value => new Date(value).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');

export function scheduleCalendar(schedule, now = Date.now()) {
  const { week } = scheduleWeek(now, schedule.zone);
  const events = schedule.slots.filter(slot => slot.reminder).map(slot => {
    const current = slotOccurrence(slot, week, schedule.zone);
    const firstWeek = current.start >= now ? week : offsetWeek(week, 1);
    const dates = Array.from({ length: 52 }, (_, index) =>
      icsTime(slotOccurrence(slot, offsetWeek(firstWeek, index), schedule.zone).start));
    return [
      'BEGIN:VEVENT', 'UID:' + slot.id + '@jingjin-practice.local', 'DTSTAMP:' + icsTime(now),
      'SEQUENCE:' + (slot.sequence ?? 0), 'DTSTART:' + dates[0], 'DURATION:PT30M',
      ...dates.slice(1).map(date => 'RDATE:' + date),
      'SUMMARY:经金面试陪练 · ' + slot.questionCount + ' 题', 'DESCRIPTION:打开经金面试陪练首页开始本场练习。',
      'BEGIN:VALARM', 'TRIGGER:PT0M', 'ACTION:DISPLAY', 'DESCRIPTION:练习时间到了。', 'END:VALARM', 'END:VEVENT'
    ];
  });
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Jingjin Practice//Study Schedule//ZH',
    'CALSCALE:GREGORIAN', ...events.flat(), 'END:VCALENDAR', ''].join('\r\n');
}
