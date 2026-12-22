import questionBank from '../../../a_questions/题库_v1.0.json';
import { phaseOf } from './practice-record.js';

const KEY = 'lingnan-interview-v1';
const defaults = { target: '中山大学岭南学院', theme: 'auto', weekly: 3, rhythm: '' };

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
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
}

export function createLocalService(questions = questionBank, { delay = 550 } = {}) {
  const types = [...new Set(questions.map(question => question.type))];
  const topics = [...new Set(questions.map(question => question.topic))].sort((a, b) => a.localeCompare(b, 'zh'));
  const read = () => ({ settings: defaults, records: {}, review: [], ...load() });
  const persist = state => localStorage.setItem(KEY, JSON.stringify(state));
  const update = fn => {
    const state = read();
    const result = fn(state);
    persist(state);
    return structuredClone(result);
  };
  const get = id => read().records[id] ?? null;
  const pause = () => new Promise(resolve => setTimeout(resolve, delay));

  function matchingQuestions({ language, type, topic }) {
    return questions.filter(q => (!language || q.language === language) &&
      (!type || q.type === type) && (!topic || q.topic === topic));
  }

  function choose({ questionId, excludeId, ...filters }) {
    const pool = questionId ? questions.filter(q => q.question_id === questionId) : matchingQuestions(filters);
    const fresh = pool.filter(q => q.question_id !== excludeId);
    const candidates = fresh.length ? fresh : pool;
    return candidates[Math.floor(Math.random() * candidates.length)];
  }

  function create(options = {}) {
    const question = choose(options);
    if (!question) throw new Error('当前条件下没有题目，请修改筛选。');
    return update(state => {
      const id = crypto.randomUUID();
      const record = {
        id, question, mode: options.mode ?? 'random', stage: 'awaiting_initial',
        createdAt: Date.now(), initialSeconds: options.initialSeconds ?? 90,
        revisionSeconds: options.revisionSeconds ?? 60,
        answers: {}, drafts: {}, locked: {}, evidence: [],
        failOnce: options.failOnce === true, completedAt: null
      };
      state.records[id] = record;
      return record;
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
          ? 'You mentioned “' + excerpt + '”. Which assumption connects your argument to ' + question.topic + ', and when might the result change?'
          : '你提到「' + excerpt + '」。围绕' + question.topic + '，请补充一个关键假设，并说明它变化时结论会怎样。';
        record.stage = 'awaiting_revision';
      } else {
        record.stage = 'complete';
        record.completedAt ??= Date.now();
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
    countQuestions: (filters = {}) => matchingQuestions(filters).length,
    getQuestion: id => questions.find(q => q.question_id === id),
    getQuestionFilters: () => ({ types, topics }),
    list: () => Object.values(read().records).sort((a, b) => b.createdAt - a.createdAt),
    getSettings: () => ({ ...defaults, ...read().settings }),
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
    draft(id, phase, text) {
      return update(state => {
        const record = state.records[id];
        if (record.stage === 'awaiting_' + phase && record.mode !== 'mock') record.drafts[phase] = text;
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
