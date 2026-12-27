export function completedQuestionIds(records) {
  return new Set(records.filter(record => record.stage === 'complete').map(record => record.question.question_id));
}

export function questionCounts(questions, completed) {
  const done = questions.reduce((count, question) => count + Number(completed.has(question.question_id)), 0);
  return { done, remaining: questions.length - done };
}

export function localMastery(scope) {
  const key = () => 'jingwei-mastery-v1:' + scope();
  const getMastered = () => {
    try {
      const saved = JSON.parse(localStorage.getItem(key()));
      return new Set(Array.isArray(saved) ? saved : []);
    } catch {
      return new Set();
    }
  };
  return {
    getMastered,
    setMastered(questionId, mastered) {
      const ids = getMastered();
      if (mastered) ids.add(questionId);
      else ids.delete(questionId);
      localStorage.setItem(key(), JSON.stringify([...ids]));
    }
  };
}

export function drawPool(questions, mastered, excludeId) {
  const eligible = questions.filter(question => !mastered.has(question.question_id));
  const fresh = eligible.filter(question => question.question_id !== excludeId);
  return fresh.length ? fresh : eligible;
}

export function drawQuestions(pool, count) {
  if (!Number.isInteger(count) || count < 1 || count > 5 || pool.length < count) {
    throw new Error('可抽题量不足。请减少本场题数、放宽筛选或取消部分掌握标记。');
  }
  const available = [...pool];
  return Array.from({ length: count }, () =>
    available.splice(Math.floor(Math.random() * available.length), 1)[0].question_id);
}
