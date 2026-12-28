// Display mode recorded for the actual generation, not the current server configuration.
export function coachLabel(source) {
  const model = typeof source?.model === 'string' && source.model ? ' · ' + source.model : '';
  switch (source?.mode) {
    case 'compatible': if(source?.model==='B-v2.1-replay') return 'B 岗演练回放 · 固定样例，无在线生成'; return (source?.model==='fixture-ui-not-real-AI'?'接口回放（合成测试）':source?.rules==='B-v2.1'?'模型接口 · B v2.1':'模型接口 · 历史版本') + model;
    case 'custom': return '自定义生成服务（模型真实性未标定）' + model;
    case 'demo': return '规则演示 · 不作能力评价';
    case 'mixed': return '生成来源不一致';
    default: return '生成来源未标明';
  }
}
export function recordCoach(record, phase, online) {
  if (!online) return {mode:'demo'};
  return record.providerProvenance?.[phase] ?? {mode:'unknown'};
}
export function activeCoachNotice(source) {
  if (source?.mode === 'compatible') return '提交后，答题文本与必要题目、资料将发送到 '+[source.model,source.destination].filter(Boolean).join(' · ')+' 模型 API，可能产生费用；如使用第三方服务，请勿输入个人敏感信息。录音在本机转写，不发送原始音频。反馈是练习建议，不代替教师评价。';
  if (source?.mode === 'demo') return '当前为规则演示，不调用真实 AI 模型，反馈不代表能力评价。可通过在线启动器使用自己的 API Key。';
  return '当前生成服务未标明模型真实性，请先核实本机配置。答题文本与必要题目、资料可能发送至所配置的服务；请勿输入个人敏感信息。';
}
