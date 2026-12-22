import { button, formatTime } from './page-elements.js';

export function interviewPanel(record, phase, state) {
  const deadline = record.interview.thinkingDeadline[phase];
  const reading = state.reading?.id === record.id && state.reading.phase === phase;
  const seconds = deadline === undefined ? record.interview.thinkingSeconds[phase] :
    Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
  const label = phase === 'initial' ? '朗读题目' : '朗读追问';
  return `<div class="recorder interview-preparation">
    <p class="overline">模拟面试官</p>
    ${reading ? `<p>正在${label}…</p>${button('跳过朗读', 'skip-reading', 'button secondary')}` :
      deadline === undefined ? `<p>${phase === 'initial' ? '题干已就绪。' : '请准备回答追问。'}${seconds ? `朗读结束后有 ${seconds} 秒思考时间。` : '朗读结束后进入作答。'}</p>
        <div class="actions">${button(label, 'read-question', 'button primary')}${button('直接开始思考', 'skip-reading', 'button secondary')}</div>` :
      `<p>${seconds > 0 ? '思考时间' : '可以开始作答'}</p>
        <div class="timer" id="thinking-timer" aria-label="剩余思考时间">${formatTime(seconds)}</div>
        ${button(seconds > 0 ? '提前开始作答' : '开始作答', 'start-interview-answer', 'button primary')}`}
  </div>`;
}
