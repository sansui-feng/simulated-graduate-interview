import assert from 'node:assert/strict';
import test from 'node:test';
import { completedQuestionIds, drawPool, drawQuestions, questionCounts } from '../02_网页源码/03_服务适配/question-progress.js';
import { filteredGroups } from '../02_网页源码/03_服务适配/http-filtered-groups.js';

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
  const next = await groups.next('group-01');
  assert.equal(next.question.question_id, 'Q004');
  assert.deepEqual(keys, ['group-01-0', 'group-01-1']);
  records.get(next.id).stage = 'complete';
  records.get(next.id).completedAt = 500;
  assert.equal(groups.listGroups()[0].endedAt, 500);
  assert.equal(groups.decorate([...records.values()]).every(item => item.groupId === 'group-01'), true);
});
