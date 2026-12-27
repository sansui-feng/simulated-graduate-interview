import { scheduleWeek } from './study-schedule.js';
import { practiceService as service, online } from './practice-service.js';

const storageKey = () => 'jingwei-review-v1:' + (online ? 'studio:' + service.coachProvider().mode : 'offline');
export const reviewTrack = value => ['academic', 'professional'].includes(value) ? value : null;
export const reviewKey = (questionId, track) => questionId + ':' + (reviewTrack(track) ?? 'legacy');
export const reviewToday = (zone, now = Date.now()) => scheduleWeek(now, zone ?? 'Asia/Shanghai').today;

export function reviewDate(day, offset) {
  const date = new Date(day + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

export function improvementFor(record) {
  return record?.evidenceByPhase?.revision?.coach?.improvement_task?.title ||
    record?.trackReview?.improvement_task || record?.gap || '';
}

export function reviewState() {
  try {
    const stored = localStorage.getItem(storageKey());
    if (stored) {
      const state = JSON.parse(stored);
      if (Array.isArray(state?.entries) && state.attempts && typeof state.attempts === 'object') return state;
    }
  } catch {
    // Historical practice remains available even when browser storage is unavailable.
  }
  const records = service.list();
  const today = reviewToday(service.getSettings().schedule?.zone);
  return {
    entries: service.getReview().map(questionId => {
      const source = records.find(record => record.stage === 'complete' && record.question.question_id === questionId);
      return { questionId, sourceId: source?.id, track: reviewTrack(source?.interviewTrack), due: today };
    }),
    attempts: {}
  };
}

function save(state) {
  try {
    localStorage.setItem(storageKey(), JSON.stringify(state));
  } catch {
    throw new Error('浏览器未能保存重练安排，请检查站点存储权限。');
  }
}

export function scheduleReview(questionId, track, sourceId, due) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(due) || !Number.isFinite(Date.parse(due)) || reviewDate(due, 0) !== due) {
    throw new Error('请选择有效的重练日期。');
  }
  const state = reviewState();
  const key = reviewKey(questionId, track);
  const previous = state.entries.find(entry => reviewKey(entry.questionId, entry.track) === key);
  const running = previous?.attemptId && service.get(previous.attemptId);
  const entry = { questionId, track: reviewTrack(track), sourceId, due };
  if (running && !['complete', 'abandoned'].includes(running.stage)) entry.attemptId = running.id;
  state.entries = state.entries.filter(item => reviewKey(item.questionId, item.track) !== key);
  state.entries.push(entry);
  save(state);
}

export function removeQuestionReviews(questionId) {
  const state = reviewState();
  const entries = state.entries.filter(entry => entry.questionId !== questionId);
  if (entries.length !== state.entries.length) save({ ...state, entries });
}

export function removeReview(key) {
  const state = reviewState();
  state.entries = state.entries.filter(entry => reviewKey(entry.questionId, entry.track) !== key);
  save(state);
}

export function reviewQueue(state = reviewState()) {
  return state.entries.filter(entry => !entry.attemptId || service.get(entry.attemptId)?.stage !== 'complete')
    .sort((a, b) => a.due.localeCompare(b.due));
}

export function attachReviewAttempt(entry, record) {
  const state = reviewState();
  const current = state.entries.find(item => reviewKey(item.questionId, item.track) === reviewKey(entry.questionId, entry.track));
  if (current) current.attemptId = record.id;
  state.attempts[record.id] = { sourceId: entry.sourceId };
  save(state);
}

export function routineActivity(records, today, zone, attempts = reviewState().attempts) {
  const completed = records.filter(record => record.stage === 'complete' && record.completedAt)
    .sort((a, b) => a.completedAt - b.completedAt);
  const seen = new Set();
  let newToday = false, reviewTodayDone = false, firstReviewToday = false, everReviewed = false;
  for (const record of completed) {
    const id = record.question.question_id;
    const onDate = reviewToday(zone, record.completedAt) === today;
    if (!seen.has(id) && onDate && !Object.hasOwn(attempts, record.id)) newToday = true;
    seen.add(id);
    if (Object.hasOwn(attempts, record.id)) {
      reviewTodayDone ||= onDate;
      firstReviewToday ||= !everReviewed && onDate;
      everReviewed = true;
    }
  }
  return { newToday, reviewTodayDone, firstReviewToday, seen };
}
