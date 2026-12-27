// The current Studio API accepts one explicit question ID. Only sessions that
// need a locally filtered multi-question pool use these browser-side groups.
// Mirrors d_backend.coach_contract.summarize for browser-composed groups only.
// A group is a set of real completed D records: no inference, scoring or model call.
const tagLabels = Object.freeze({
  concept_error: '概念或方向混淆', mechanism_gap: '机制链断点', condition_missing: '缺成立条件 / 结论绝对化',
  knowledge_gap: '知识点缺口', evidence_gap: '证据缺口', caliber_missing: '口径 / 时间 / 单位缺失',
  evidence_overreach: '结论超出证据', fact_inference_confusion: '事实与推断混同', structure_unclear: '表达缺结构'
});
export function summarizeFiltered(completed, sessionId) {
  const coaches = completed.map(r => r.evidenceByPhase?.revision?.coach);
  if (!coaches.some(c => c && Object.keys(c).length)) return undefined;
  const counts = new Map(Object.keys(tagLabels).map(k => [k, 0]));
  let missing = 0;
  for (const c of coaches) {
    const tags = new Set((Array.isArray(c?.weakness_tags) ? c.weakness_tags : []).filter(k => counts.has(k)));
    if (!tags.size) missing++;
    for (const k of tags) counts.set(k, counts.get(k) + 1);
  }
  const sorted = [...counts].filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  const top = sorted.filter(([, n]) => n >= 2 && n === sorted[0][1]).slice(0, 2);
  return { stage: 'session_summary', session_id: sessionId, rounds: completed.length,
    by_tag: Object.fromEntries(sorted), top_tags: top.map(([k]) => k), rounds_without_tags: missing,
    summary_text: top.length ? '本场重复出现的薄弱点：' + top.map(([k, n]) => tagLabels[k] + '（' + n + ' 轮）').join('、') :
      '本场暂无可聚合的薄弱点，可按单题复盘逐轮查看。' };
}

export function filteredGroups({ local, save, scope, record, open, end }) {
  const key = () => 'filtered-groups:' + scope();
  const read = () => local(key(), {});
  const write = (id, group) => save(key(), { ...read(), [id]: group });

  function listGroups() {
    return Object.values(read()).map(group => {
      const records = group.items.map(record).filter(Boolean).map(item => ({ ...item, groupId: group.id }));
      const completed = records.filter(item => item.stage === 'complete');
      const finished = completed.length === group.questions.length;
      return { ...group, size: group.questions.length, records, completed, summary: summarizeFiltered(completed, group.id),
        endedAt: group.endedAt ?? (finished ? completed.at(-1).completedAt : null) };
    }).filter(group => group.records.length);
  }

  function decorate(records) {
    const groupByItem = new Map(Object.values(read()).flatMap(group => group.items.map(id => [id, group.id])));
    return records.map(item => groupByItem.has(item.id) ? { ...item, groupId: groupByItem.get(item.id) } : item);
  }

  async function next(id) {
    const group = read()[id];
    if (!group || group.endedAt) throw new Error('本场已经结束。');
    const last = record(group.items.at(-1));
    if (last && last.stage !== 'complete') return { ...last, groupId: id };
    const index = group.items.length;
    if (index >= group.questions.length) return null;
    const item = await open(group.options, group.questions[index], id + '-' + index);
    const saved = read()[id];
    if (!saved.items.includes(item.id)) write(id, { ...saved, items: [...saved.items, item.id] });
    return { ...item, groupId: id };
  }

  return {
    decorate,
    listGroups,
    has: id => Object.hasOwn(read(), id),
    async create(id, options, questions) {
      const group = read()[id];
      if (!group) write(id, { id, options, questions, items: [], mode: options.mode ?? 'random', createdAt: Date.now() });
      const first = record(group?.items[0]);
      return first ? { ...first, groupId: id } : next(id);
    },
    next,
    async end(id) {
      const group = read()[id];
      const last = record(group.items.at(-1));
      if (last && last.stage !== 'complete' && last.stage !== 'abandoned') await end(last.sessionId);
      write(id, { ...read()[id], endedAt: Date.now() });
    }
  };
}
