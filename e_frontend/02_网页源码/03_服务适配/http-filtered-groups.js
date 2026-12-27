// The current Studio API accepts one explicit question ID. Only sessions that
// need a locally filtered multi-question pool use these browser-side groups.
export function filteredGroups({ local, save, scope, record, open, end }) {
  const key = () => 'filtered-groups:' + scope();
  const read = () => local(key(), {});
  const write = (id, group) => save(key(), { ...read(), [id]: group });

  function listGroups() {
    return Object.values(read()).map(group => {
      const records = group.items.map(record).filter(Boolean).map(item => ({ ...item, groupId: group.id }));
      const completed = records.filter(item => item.stage === 'complete');
      const finished = completed.length === group.questions.length;
      return { ...group, size: group.questions.length, records, completed,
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
