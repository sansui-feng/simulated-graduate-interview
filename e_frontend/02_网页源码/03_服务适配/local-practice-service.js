import { migrateTarget } from './target-programs.js';
import { preferred } from '../00_页面/interview-track.js';
import questionBank from '../../../a_questions/题库_v1.0.json';
import { phaseOf } from './practice-record.js';
import { isPublishedQuestion } from './question-source.js';
import { chapterForQuestion, topicCatalog, topicName } from './topic-catalog.js';
import { offsetWeek, scheduleWeek, slotOccurrence, validQuestionCount, validateSchedule } from './study-schedule.js';

const KEY = 'lingnan-interview-v1';
const defaults = { target: '中山大学', theme: 'auto', weekly: 3, rhythm: '' };

// These three examples match topic coverage in C's retrieval-smoke fixture.
const demoEvidence = {
  Q001: [{ title: '曼昆《宏观经济学》', summary: '回顾财政扩张、利率变化与投资挤出之间的关系。',
    locator: '第九版，第 12 章，书页 260（C 岗 OCR 样例，原页待核）' }],
  Q032: [{ title: '2026 年 11 月金融统计数据报告', summary: '练习在同一统计期内区分累计增量、期末存量和存量同比。',
    locator: '中国人民银行 · 2026 年 11 月（C 岗社融检索样例）',
    url: 'https://www.pbc.gov.cn/goutongjiaoliu/113456/113469/2026121415432414320/index.html' }],
  Q064: [{ title: '中国货币网 · 银行间质押式回购', summary: '用全日 DR007 的观测值练习说明市场利率的期限与统计口径。',
    locator: '全日 DR007 · 2026-12-16（C 岗逐日数据样例）',
    url: 'https://www.chinamoney.com.cn/chinese/bkdatapm/?tab=2' }]
};

function load() {
  let raw;
  try {
    raw = localStorage.getItem(KEY);
  } catch {
    throw new Error('无法访问本浏览器的练习记录。请检查站点存储权限。');
  }
  if (raw === null) return {};
  try {
    const state = JSON.parse(raw);
    if (state && typeof state === 'object' && !Array.isArray(state)) return state;
  } catch {
    // Keep the original stored data when it cannot be decoded.
  }
  throw new Error('本机练习记录暂时无法读取。现有数据仍保留。');
}

export function createLocalService(bank = questionBank, { delay = 550, questionChapterIds = {} } = {}) {
  const questions = bank.filter(isPublishedQuestion);
  const chaptersById = new Map(topicCatalog.flatMap(subject =>
    subject.chapters.map(chapter => [chapter.id, { subject, chapter }])
  ));
  const questionById = new Map(questions.map(question => [question.question_id, question]));
  const classificationFor = id => chaptersById.get(questionChapterIds[id]) ?? chapterForQuestion(questionById.get(id));
  const types = [...new Set(questions.map(question => question.type))];
  const topics = [...new Set(questions.map(question => question.topic))].sort((a, b) => a.localeCompare(b, 'zh'));
  function read(forUpdate = false) {
    const empty = { settings: defaults, records: {}, groups: {}, plannedRuns: {}, review: [], mastered: [] };
    try {
      return { ...empty, ...load() };
    } catch (error) {
      if (forUpdate) throw error;
      return empty;
    }
  }
  function persist(state) {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      throw new Error('本浏览器未能保存练习。请检查存储权限或可用空间。');
    }
  }
  const update = fn => {
    const state = read(true);
    const result = fn(state);
    persist(state);
    return structuredClone(result);
  };
  const get = id => read().records[id] ?? null;
  const pause = () => new Promise(resolve => setTimeout(resolve, delay));

  function matchingQuestions({ language, type, topic, subjectId, chapterId }) {
    return questions.filter(question => {
      const classification = classificationFor(question.question_id);
      return (!language || question.language === language) && (!type || question.type === type) &&
        (!topic || question.topic === topic || topicName(question.topic) === topic) && (!subjectId || classification?.subject.id === subjectId) &&
        (!chapterId || classification?.chapter.id === chapterId);
    });
  }

  function candidateQuestions({ questionId, excludeId, ...filters }) {
    if (questionId) return questions.filter(q => q.question_id === questionId);
    const mastered = new Set(read().mastered ?? []);
    const pool = matchingQuestions(filters).filter(q => !mastered.has(q.question_id));
    const fresh = pool.filter(q => q.question_id !== excludeId);
    return [...(fresh.length ? fresh : pool)];
  }

  function addRecord(state, question, options, groupId = null) {
    const id = crypto.randomUUID();
    const record = {
      id, question, groupId, interviewTrack: options.interview_track ?? null, mode: options.mode ?? 'random', stage: 'awaiting_initial',
      createdAt: Date.now(), initialSeconds: options.initialSeconds ?? 90,
      revisionSeconds: options.revisionSeconds ?? 60,
      answers: {}, drafts: {}, locked: {}, evidence: [],
      failOnce: options.failOnce === true, completedAt: null,
      filters: Object.fromEntries(['subjectId', 'chapterId', 'language', 'type', 'topic']
        .filter(key => options[key]).map(key => [key, options[key]]))
    };
    if (record.mode === 'mock') {
      record.interview = {
        thinkingSeconds: { initial: options.initialThinking ?? 30, revision: options.revisionThinking ?? 15 },
        thinkingDeadline: {}
      };
    }
    state.records[id] = record;
    return record;
  }

  function createInState(state, options) {
    options = {...options, interview_track: options.interview_track || preferred()};
    const pool = candidateQuestions(options);
    if (!pool.length) {
      const mastered = new Set(state.mastered ?? []);
      const blocked = !options.questionId && matchingQuestions(options).some(q => mastered.has(q.question_id));
      throw new Error(blocked ? '符合条件的题都标记为已掌握，可在成长页「题库进度」取消掌握。' : '当前条件下没有题目，请修改筛选。');
    }
    const size = options.mode === 'mock' || options.questionId ? 1 : options.questionCount ?? 1;
    if (!validQuestionCount(size) || pool.length < size) {
      const mastered = new Set(state.mastered ?? []);
      const blocked = !options.questionId && matchingQuestions(options).some(q => mastered.has(q.question_id));
      throw new Error(blocked ? '可用题目不足：已掌握的题不会被抽到，可降低题数、放宽筛选或在成长页「题库进度」取消掌握。' : '当前题量不足，请降低本场题数或放宽筛选。');
    }
    const selected = [];
    for (let index = 0; index < size; index++) {
      selected.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
    }
    if (size === 1) return addRecord(state, selected[0], options);
    const groupId = crypto.randomUUID();
    const first = addRecord(state, selected[0], options, groupId);
    state.groups[groupId] = {
      id: groupId, mode: first.mode, options: { ...options, failOnce: false }, questions: selected, recordIds: [first.id],
      createdAt: first.createdAt, endedAt: null
    };
    return first;
  }

  function create(options = {}) {
    return update(state => createInState(state, options));
  }

  function plannedRun(state, key) {
    const first = state.records[state.plannedRuns[key]?.recordId];
    if (!first) return null;
    const group = first.groupId && groupSummary(state, first.groupId);
    if (group) {
      const last = group.records.at(-1);
      return {
        done: group.completed.length === group.size, ended: Boolean(group.endedAt),
        route: group.endedAt ? 'group-review/' + group.id :
          (last.stage === 'complete' ? 'review/' : 'session/') + last.id
      };
    }
    const done = first.stage === 'complete';
    return { done, ended: done || first.stage === 'abandoned', route: (done ? 'review/' : 'session/') + first.id };
  }

  function scheduleOverview(state, now) {
    const schedule = state.settings.schedule;
    if (!schedule?.slots.length) return null;
    const { zone, slots } = schedule;
    const { week, today } = scheduleWeek(now, zone);
    const current = slots.map(slot => {
      const occurrence = slotOccurrence(slot, week, zone);
      return { ...occurrence, run: plannedRun(state, occurrence.key) };
    });
    const completed = current.filter(item => item.run?.done).length;
    const candidates = current.map(item => {
      if (item.run && !item.run.ended) return { ...item, route: item.run.route };
      if (item.date < today || item.run?.ended) return slotOccurrence(item, offsetWeek(week, 1), zone);
      return { ...item };
    });
    const next = candidates.sort((a, b) => Number(Boolean(b.route)) - Number(Boolean(a.route)) || a.start - b.start)[0];
    const due = current.filter(item => item.reminder && !item.run && item.start <= now &&
      now - item.start < 2 * 60 * 60 * 1000).sort((a, b) => a.start - b.start);
    return { zone, next, due, completed, total: slots.length };
  }

  function startPlanned(slotId, week, now = Date.now()) {
    return update(state => {
      const existing = plannedRun(state, slotId + '@' + week);
      if (existing) return existing.route;
      const schedule = state.settings.schedule;
      const slot = schedule?.slots.find(item => item.id === slotId);
      if (!slot) throw new Error('这个时段已调整。请从首页重新选择。');
      const thisWeek = scheduleWeek(now, schedule.zone).week;
      if (week !== thisWeek && week !== offsetWeek(thisWeek, 1)) {
        throw new Error('这个时段已过期。请从首页重新选择。');
      }
      const occurrence = slotOccurrence(slot, week, schedule.zone);
      const first = createInState(state, { mode: 'random', questionCount: slot.questionCount });
      state.plannedRuns[occurrence.key] = { recordId: first.id };
      return 'session/' + first.id;
    });
  }

  function saveSchedule(slots, zone) {
    validateSchedule(slots, zone);
    return update(state => {
      const previous = state.settings.schedule;
      const next = slots.map(slot => {
        const old = previous?.slots.find(item => item.id === slot.id);
        const changed = old && (old.weekday !== slot.weekday || old.time !== slot.time ||
          old.questionCount !== slot.questionCount || old.reminder !== slot.reminder || previous.zone !== zone);
        return { ...slot, sequence: (old?.sequence ?? 0) + Number(Boolean(changed)) };
      });
      state.settings.schedule = { slots: next, zone };
      return state.settings.schedule;
    });
  }

  function groupSummary(state, id) {
    const group = state.groups[id];
    if (!group) return null;
    const records = group.recordIds.map(recordId => state.records[recordId]);
    const completed = records.filter(record => record.stage === 'complete');
    return {
      id, mode: group.mode, createdAt: group.createdAt, endedAt: group.endedAt,
      size: group.questions.length, records, completed
    };
  }

  function nextInGroup(id) {
    return update(state => {
      const group = state.groups[id];
      if (!group || group.endedAt) return null;
      const active = state.records[group.recordIds.at(-1)];
      if (active.stage !== 'complete') return active;
      const question = group.questions[group.recordIds.length];
      if (!question) return null;
      const record = addRecord(state, question, group.options, id);
      group.recordIds.push(record.id);
      return record;
    });
  }

  function endGroup(id) {
    return update(state => {
      const group = state.groups[id];
      if (!group || group.endedAt) return;
      const latest = state.records[group.recordIds.at(-1)];
      if (latest.stage.endsWith('_running')) throw new Error('请等本题处理完成后结束本场。');
      if (latest.stage !== 'complete') latest.stage = 'abandoned';
      group.endedAt = Date.now();
    });
  }

  async function finish(id, phase) {
    await pause();
    return update(state => {
      const record = state.records[id];
      if (record.stage !== phase + '_running') return record;
      if (record.failOnce && phase === 'revision') {
        record.failOnce = false;
        record.stage = 'revision_failed';
        return record;
      }
      if (phase === 'initial') {
        const question = record.question;
        const excerpt = record.answers.initial.text.trim().slice(0, 42);
        record.followup = question.language === 'en'
          ? 'You mentioned “' + excerpt + '”. Which assumption connects your argument to ' + topicName(question.topic) + ', and when might the result change?'
          : '你提到「' + excerpt + '」。围绕' + topicName(question.topic) + '，请补充一个关键假设，并说明它变化时结论会怎样。';
        if (record.interviewTrack === 'professional') {
          record.followup = question.language === 'en'
            ? 'You mentioned “' + excerpt + '”. What would you recommend in practice, and which constraint might change that decision?'
            : '你提到「' + excerpt + '」。如果你要作出实际决策，你会怎么做？哪项约束可能改变这个判断？';
        }
        record.stage = 'awaiting_revision';
      } else {
        record.stage = 'complete';
        record.completedAt ??= Date.now();
        const group = state.groups[record.groupId];
        if (group && group.recordIds.length === group.questions.length) group.endedAt ??= record.completedAt;
        const changed = record.answers.initial.text !== record.answers.revision.text;
        record.feedback = changed
          ? '重答中有新增表述。回看追问，检查是否把关键条件与结论连起来。'
          : '这次两份作答的文字一致。重练时可以围绕追问补充一个适用条件。';
        record.gap = '下次用一句话先给结论，再说明机制和限制。';
        record.evidence = demoEvidence[record.question.question_id] ?? [];
        record.scores = [
          { title: '概念与机制', status: '待联调', detail: '正式评价需要陪练评分服务。' },
          { title: '追问响应', status: '演示反馈', detail: changed ? '检测到重答与初答不同。' : '重答与初答一致。' },
          { title: '语音流利度', status: '未评估', detail: '正式评估需要音频分析或可信转写时间戳。' }
        ];
      }
      return record;
    });
  }

  return {
    create,
    get,
    saveSchedule,
    startPlanned,
    getScheduleOverview: (now = Date.now()) => scheduleOverview(read(), now),
    getGroup: id => groupSummary(read(), id),
    listGroups() {
      const state = read();
      return Object.keys(state.groups).map(id => groupSummary(state, id)).sort((a, b) => b.createdAt - a.createdAt);
    },
    nextInGroup,
    endGroup,
    countQuestions: (filters = {}) => matchingQuestions(filters).length,
    getQuestion: id => questionById.get(id),
    listQuestions: () => questions.slice(),
    getQuestionFilters: (filters = {}) => ({
      types,
      topics: filters.chapterId ? matchingQuestions({ chapterId: filters.chapterId }).map(question => question.topic) : topics
    }),
    getCatalog: () => topicCatalog,
    getChapter: id => classificationFor(id)?.chapter ?? null,
    list: () => Object.values(read().records).sort((a, b) => b.createdAt - a.createdAt),
    getStorageNotice() {
      try {
        load();
        return '';
      } catch (error) {
        return error.message;
      }
    },
    getSettings: () => migrateTarget({ ...defaults, ...read().settings }),
    saveSettings: settings => update(state => state.settings = { ...state.settings, ...settings }),
    getReview: () => read().review,
    abandon(id) {
      return update(state => {
        const record = state.records[id];
        if (record.stage !== 'complete' && !record.stage.endsWith('_running')) record.stage = 'abandoned';
        return record;
      });
    },
    toggleReview: id => update(state => {
      state.review = state.review.includes(id) ? state.review.filter(item => item !== id) : [...state.review, id];
      return state.review;
    }),
    getMastered: () => read().mastered ?? [],
    toggleMastered: id => update(state => {
      state.mastered = (state.mastered ?? []).includes(id) ? state.mastered.filter(item => item !== id) : [...(state.mastered ?? []), id];
      return state.mastered;
    }),
    classify: id => { const item = classificationFor(id); return item ? { subjectId: item.subject.id, chapterId: item.chapter.id } : null; },
    draft(id, phase, text) {
      return update(state => {
        const record = state.records[id];
        if (record.stage === 'awaiting_' + phase && record.mode !== 'mock') record.drafts[phase] = text;
        return record;
      });
    },
    startThinking(id, phase) {
      return update(state => {
        const record = state.records[id];
        if (record.stage === 'awaiting_' + phase && record.interview && !record.locked[phase]) {
          record.interview.thinkingDeadline[phase] ??= Date.now() + record.interview.thinkingSeconds[phase] * 1000;
        }
        return record;
      });
    },
    lock(id, phase, duration) {
      return update(state => {
        const record = state.records[id];
        if (record.stage === 'awaiting_' + phase) record.locked[phase] ??= { duration };
        return record;
      });
    },
    async transcribe({ blob, language }) {
      if (!blob?.size) throw new Error('这段录音没有可用内容。');
      await pause();
      return {
        text: language === 'en'
          ? 'I would state the conclusion first, then explain the mechanism and its assumptions.'
          : '我会先说明结论，再解释传导机制和成立条件。',
        demo: true
      };
    },
    async submit(id, phase, answer) {
      if (!answer.text.trim() || answer.text.length > 8000) throw new Error('请输入 1–8000 字的回答。');
      const record = update(state => {
        const item = state.records[id];
        if (item.stage !== 'awaiting_' + phase) return item;
        if (item.mode === 'mock' && (answer.input !== 'voice' || !item.locked[phase])) {
          throw new Error('模拟面试需要提交本段已锁定的录音。');
        }
        item.answers[phase] = answer;
        item.stage = phase + '_running';
        return item;
      });
      return record.stage === phase + '_running' ? finish(id, phase) : record;
    },
    async retry(id) {
      const phase = phaseOf(get(id));
      const record = update(state => {
        const item = state.records[id];
        if (item.stage === phase + '_failed') item.stage = phase + '_running';
        return item;
      });
      return record.stage === phase + '_running' ? finish(id, phase) : record;
    },
    resume(id) {
      const record = get(id);
      return record?.stage.endsWith('_running') ? finish(id, phaseOf(record)) : Promise.resolve(record);
    },
    evidence: id => get(id)?.evidence ?? [],
    scores: id => get(id)?.scores ?? []
  };
}
