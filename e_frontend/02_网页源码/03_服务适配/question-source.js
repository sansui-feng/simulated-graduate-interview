const approvedAiSource = /^AI\s*模拟题\s*[·｜|]\s*已审核(?:\s*[·｜|：:]|$)/i;

export function isPublishedQuestion(question) {
  const source = question.source ?? '';
  return !/^AI\s*(模拟题|候选题)/i.test(source) || approvedAiSource.test(source);
}

export function questionSourceLabel(question) {
  const source = question.source ?? '';
  if (approvedAiSource.test(source)) return 'AI 模拟题 · 已审核';
  if (/面经/.test(source)) return '面经改写';
  if (/原创/.test(source)) return '原创练习';
  if (/教材|金融学|经济学|投资学|公司理财/.test(source)) return '教材或资料题';
  return '资料练习';
}
