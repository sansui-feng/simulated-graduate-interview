// 做题进度：从练习记录按题号去重，统计已做/未做，供题库进度页和科目、章节列表使用。
export function doneIndex(records) {
  const index = new Map();
  for (const record of records ?? []) {
    if (record?.stage !== 'complete') continue;
    const id = record.question?.question_id;
    if (!id) continue;
    const item = index.get(id) ?? { attempts: 0, lastCompletedAt: 0 };
    item.attempts += 1;
    item.lastCompletedAt = Math.max(item.lastCompletedAt, record.completedAt ?? 0);
    index.set(id, item);
  }
  return index;
}

export function coverage(questions, done, match = () => true) {
  let total = 0;
  let finished = 0;
  for (const question of questions ?? []) {
    if (!match(question)) continue;
    total += 1;
    if (done.has(question.question_id)) finished += 1;
  }
  return { total, done: finished, undone: total - finished };
}

export function typeSummary(questions, done) {
  const rows = new Map();
  for (const question of questions ?? []) {
    const row = rows.get(question.type) ?? { type: question.type, total: 0, done: 0, undone: 0 };
    row.total += 1;
    if (done.has(question.question_id)) row.done += 1;
    else row.undone += 1;
    rows.set(question.type, row);
  }
  return [...rows.values()];
}

export function bankFilterFromRoute(route) {
  return { 'bank-done': 'done', 'bank-undone': 'undone', 'bank-mastered': 'mastered' }[route] ?? 'all';
}

export function filterQuestions(questions, filter, { done, mastered }) {
  const list = questions ?? [];
  if (filter === 'done') return list.filter(q => done.has(q.question_id));
  if (filter === 'undone') return list.filter(q => !done.has(q.question_id));
  if (filter === 'mastered') return list.filter(q => mastered.has(q.question_id));
  return list;
}
