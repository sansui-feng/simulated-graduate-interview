import { questionSourceLabel } from '../03_服务适配/question-source.js';
import { practiceService as service, online, phaseOf } from '../03_服务适配/practice-service.js';
import { cameraPanel } from './camera-panel.js';
import { interviewPanel } from './interview-panel.js';
import { button, formatTime, h, info, link, modes, title } from './page-elements.js';

function questionPanel(question) {
  const long = question.material.length > 420;
  return `<article class="panel question" id="question" tabindex="-1">
    <div class="tags"><span>${h(question.type)}</span><span>${question.language === 'en' ? '英文' : '中文'}</span><span class="qid">${h(question.question_id)}</span></div>
    <h2>${h(question.topic)}</h2>
    <div class="stem" lang="${question.language === 'en' ? 'en' : 'zh-CN'}">${h(question.stem)}</div>
    ${question.material ? `<details class="material" ${long ? '' : 'open'}><summary>题目材料</summary>
      <div lang="${question.language === 'en' ? 'en' : 'zh-CN'}">${h(question.material)}</div>
      ${long ? button('收起材料', 'close-material', 'text-button') : ''}</details>` : ''}
    <p class="source">题源 · ${h(questionSourceLabel(question))}<br>出处 · ${h(question.source)}</p>
    ${button('去作答 ↓', 'to-answer', 'text-button mobile-jump')}
  </article>`;
}

function answerPanel(record, { mic, pending, inputs, message, interview, camera }) {
  const { id, mode, stage } = record;
  const phase = phaseOf(record);
  const key = id + ':' + phase;
  const locked = Boolean(record.locked[phase] || (online && mode==='mock' && mic.clips.get(key)?.blob));
  const active = mic.active?.key === key;
  const working = pending.has(key);
  const method = inputs.get(key) ?? 'text';
  const text = record.drafts[phase] ?? '';
  const revision = phase === 'revision';
  const heading = revision ? '重答' : '初答';
  const timing = mode === 'mock' ? record[phase + 'Seconds'] : 0;
  let body;
  if (stage.endsWith('_running')) {
    body = info(`<span class="spinner" aria-hidden="true"></span>${revision ? '正在生成复盘反馈…' : '正在生成追问…'}`);
  } else if (stage.endsWith('_failed')) {
    body = info('生成失败，已保存本阶段作答。可以在同一练习重试。', 'error') +
      button('重试生成', 'retry', 'button primary', working || (online && !record.retryable) ? 'disabled' : '');
  } else if (mode === 'mock' && record.interview && !locked && !active && !working) {
    body = online && record.interview.answerDeadline[phase] && record.interview.answerDeadline[phase] <= Date.now()
      ? info('录音未上传前关页，不会产生可恢复的音频。原时限已到，可结束本轮重开。','error')+button('结束本轮','abandon','button secondary')
      : interviewPanel(record, phase, interview)+(online && record.interview.answerDeadline[phase] ? button('结束本轮','abandon','text-button') : '');
  } else if (mode === 'mock') {
    body = `<div class="recorder"><div class="recorder-label"><span class="led ${active ? 'live' : ''}"></span>${active ? '正在录音' : locked ? '本段录音已锁定' : '等待开始'}</div>
      <div class="timer" id="timer">${formatTime(active ? Math.max(0, Math.ceil((mic.active.deadline - Date.now()) / 1000)) : locked ? 0 : timing)}</div>
      <p class="muted small">${active ? '结束作答后会自动提交。' : '语音作答 · 自动提交'}</p>
      ${working ? info(locked ? '正在处理录音并转写…' : '正在开启麦克风…') : active ? button('结束作答', 'stop-recording', 'button primary') :
        locked ? (mic.clips.has(key) || online && record.clips?.[phase]?.status!=='expired') ? button('用原录音重试', 'retry-audio', 'button primary') +
          button('结束本轮', 'abandon', 'text-button') : info('当前页面已无法取回这段录音，请重新开一轮。', 'error') +
          button('结束本轮', 'abandon', 'button secondary') :
          button('开始录音', 'record', 'button primary')}</div>`;
  } else {
    body = `<div class="input-switch" aria-label="作答方式">
      ${button('文字', 'input-text', 'switch', `aria-pressed="${method === 'text'}" ${active || working ? 'disabled' : ''}`)}
      ${button('语音', 'input-voice', 'switch', `aria-pressed="${method === 'voice'}" ${active || working ? 'disabled' : ''}`)}
      </div>
      ${method === 'voice' ? `<div class="voice-controls">
        ${active ? button('停止并转写', 'stop-recording', 'button secondary') + button('取消录音', 'cancel-recording', 'text-button') :
          working ? '<span>正在处理录音…</span>' : button('开始录音', 'record') +
          ((mic.clips.has(key) && !mic.clips.get(key).transcribed || online && record.clips?.[phase]?.status==='failed') ? button('重试转写', 'retry-audio', 'text-button') : '')}
        <p class="small muted">${online?'使用本机离线转写；录音仅在本机处理，成功后移除原音，失败暂存最多约一小时（服务运行时清理），文本可编辑。':'当前使用预置转写，提交前可以编辑。'}</p></div>` : ''}
      <form data-form="answer"><label class="answer-label" for="answer-text">${method === 'voice' ? '转写与编辑' : '你的回答'}</label>
      <textarea id="answer-text" name="answer" rows="7" maxlength="8000" required placeholder="先讲结论，再解释理由和适用条件。" ${active || working ? 'disabled' : ''}>${h(text)}</textarea>
      <div class="form-end"><span class="small muted" id="draft-status">${text ? '草稿已保存在本浏览器' : '输入后自动保存草稿'}</span>
        <button class="button primary" ${active || working || !text.trim() ? 'disabled' : ''}>提交${heading} <span aria-hidden="true">→</span></button></div></form>`;
  }
  return `<section class="panel answer" id="answer" tabindex="-1">
    <p class="overline">${revision ? '第 2 段 · 追问与重答' : '第 1 段 · 独立初答'}</p><h2 id="stage-title" tabindex="-1">${heading}</h2>
    ${revision ? `<aside class="followup"><strong>追问</strong><p>${h(record.followup)}</p></aside>` : ''}
    ${body}${mode === 'mock' ? cameraPanel(camera) : ''}${message ? info(h(message), 'error') : ''}
    ${button('↑ 回到题目', 'to-question', 'text-button mobile-jump')}
  </section>`;
}

export function practicePage(record, state) {
  const group = record.groupId && service.getGroup(record.groupId);
  const position = group ? group.records.findIndex(item => item.id === record.id) + 1 : 0;
  return `${link('← 练习首页', '', 'back-link')}${title(modes[record.mode][0], '', '专业面试 · 练习中')}
  ${group ? `<div class="section-line group-progress"><p>本场第 ${position} / ${group.size} 题</p>
    ${link('查看本场进度', 'group-review/' + group.id, 'quiet-link')}</div>` : ''}
  <ol class="steps" aria-label="练习进度"><li ${phaseOf(record) === 'initial' ? 'aria-current="step"' : ''}>初答</li><li ${phaseOf(record) === 'revision' ? 'aria-current="step"' : ''}>追问与重答</li><li>复盘</li></ol>
  <div class="practice-grid">${questionPanel(record.question)}${answerPanel(record, state)}</div>`;
}
