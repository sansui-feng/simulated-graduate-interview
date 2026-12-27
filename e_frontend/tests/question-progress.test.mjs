import assert from 'node:assert/strict';
import test from 'node:test';
import { completedQuestionIds, drawPool, drawQuestions, questionCounts } from '../02_网页源码/03_服务适配/question-progress.js';
import { filteredGroups, summarizeFiltered } from '../02_网页源码/03_服务适配/http-filtered-groups.js';

const question = question_id => ({ question_id });
const record = (id, stage) => ({ question: question(id), stage });

test('completion is counted once per question and independently of mastery', () => {
  const pool = ['Q001', 'Q002', 'Q003'].map(question);
  const completed = completedQuestionIds([
    record('Q001', 'complete'), record('Q001', 'complete'),
    record('Q002', 'awaiting_revision'), record('Q003', 'abandoned'),
    record('historical', 'complete')
  ]);
  assert.deepEqual(questionCounts(pool, completed), { done: 1, remaining: 2 });
  const mastered = new Set(['Q002']);
  assert.deepEqual(drawPool(pool, mastered, 'Q001'), [question('Q003')]);
  assert.deepEqual(drawPool([question('Q002')], mastered, 'Q002'), []);
  assert.throws(() => drawQuestions(drawPool(pool, mastered), 3), /可抽题量不足/);
  assert.deepEqual(new Set(drawQuestions(drawPool(pool, mastered), 2)), new Set(['Q001', 'Q003']));
});

test('Studio filtered sessions keep the same group and backend items after browser reconstruction', async () => {
  const values = new Map();
  const records = new Map();
  const keys = [];
  const config = {
    local: (key, fallback) => structuredClone(values.get(key) ?? fallback),
    save: (key, value) => values.set(key, structuredClone(value)),
    scope: () => 'studio:demo',
    record: id => records.get(id),
    async open(options, questionId, key) {
      keys.push(key);
      const item = { id: key, sessionId: 'studio-' + key, question: question(questionId), stage: 'awaiting_initial' };
      records.set(item.id, item);
      return item;
    },
    async end() {}
  };
  let groups = filteredGroups(config);
  const first = await groups.create('group-01', { mode: 'topic' }, ['Q003', 'Q004']);
  assert.equal(first.groupId, 'group-01');
  groups = filteredGroups(config);
  assert.equal((await groups.next('group-01')).id, first.id);
  records.get(first.id).stage = 'complete';
  records.get(first.id).evidenceByPhase = {revision:{coach:{weakness_tags:['mechanism_gap']}}};
  const next = await groups.next('group-01');
  assert.equal(next.question.question_id, 'Q004');
  assert.deepEqual(keys, ['group-01-0', 'group-01-1']);
  records.get(next.id).stage = 'complete';
  records.get(next.id).evidenceByPhase = {revision:{coach:{weakness_tags:['mechanism_gap']}}};
  records.get(next.id).completedAt = 500;
  assert.equal(groups.listGroups()[0].endedAt, 500);
  groups = filteredGroups(config);
  assert.equal(groups.listGroups()[0].summary.summary_text, '本场重复出现的薄弱点：机制链断点（2 轮）');
  assert.equal(groups.decorate([...records.values()]).every(item => item.groupId === 'group-01'), true);
});

test('filtered groups aggregate saved coach tags like native Studio; absent coach stays absent', () => {
  const r = tags => ({evidenceByPhase:{revision:{coach:{weakness_tags:tags}}}});
  assert.equal(summarizeFiltered([{}], 'g'), undefined);
  const sum = summarizeFiltered([r(['mechanism_gap','mechanism_gap','unknown','condition_missing']),
    r(['condition_missing','mechanism_gap']), r([]), {}], 'g');
  assert.deepEqual(sum.by_tag, {mechanism_gap:2,condition_missing:2});
  assert.deepEqual(sum.top_tags, ['mechanism_gap','condition_missing']);
  assert.equal(sum.rounds_without_tags,2);
  assert.equal(sum.rounds,4);
  assert.equal(sum.summary_text,'本场重复出现的薄弱点：机制链断点（2 轮）、缺成立条件 / 结论绝对化（2 轮）');
  assert.deepEqual(summarizeFiltered([r(['knowledge_gap'])], 'g').top_tags, []);
});
