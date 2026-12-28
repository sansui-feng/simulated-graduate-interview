import { recoveredDrafts } from './draft-recovery.js';
import { badge } from './interview-track.js';
import { learningLayout } from './learning-extension.js';
import { coachLabel, recordCoach, activeCoachNotice } from '../03_服务适配/coach-label.js';
import { questionSourceLabel } from '../03_服务适配/question-source.js';
import { practiceService as service, online, phaseOf } from '../03_服务适配/practice-service.js';
import { cameraPanel } from './camera-panel.js';
import { interviewPanel } from './interview-panel.js';
import { button, formatTime, h, info, link, modes, sectionNav, title } from './page-elements.js';

import { questionMaterial, questionStem } from './question-content.js';
import { topicName } from '../03_服务适配/topic-catalog.js';

function questionPanel(question) {
  const long = (question.material?.length ?? 0) > 420;
  const name = topicName(question.topic);
  return `<article class="panel question jump-target reading-card" id="question" tabindex="-1" aria-labelledby="question-title">
    <header class="reading-head">
      <div class="tags"><span>${h(question.type)}</span><span>${question.language === 'en' ? '英文' : '中文'}</span><span class="qid">${h(question.question_id)}</span></div>
      <h2 id="question-title">${h(name)}</h2>
      ${name !== question.topic ? `<p class="topic-line">${h(question.topic.split(' > ').slice(0, -1).join(' / '))}</p>` : ''}
    </header>
    ${questionStem(question.stem, question.language)}
    ${question.material ? `<details class="material jump-target" id="question-material" tabindex="-1" ${long ? '' : 'open'}><summary>题目材料</summary>
      ${questionMaterial(question.material, question.language)}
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
  const voiceUnavailable = !service.asrAvailable();
  const method = voiceUnavailable ? 'text' : inputs.get(key) ?? 'text';
  const text = record.drafts[phase] ?? '';
  const revision = phase === 'revision';
  const heading = revision ? '重答' : '初答';
  const timing = mode === 'mock' ? record[phase + 'Seconds'] : 0;
  let body;
  if (!online && mode === 'mock') {
    // A legacy unfinished demo may be restored after upgrading. Never advance it.
    body = info(h(service.asrMessage()) + ' 旧版模拟口答不能继续录音或生成反馈。') +
      button('结束本轮', 'abandon', 'button secondary');
  } else if (stage.endsWith('_running') || (online && working && method==='text' && mode!=='mock' && !stage.endsWith('_failed'))) {
    body = info(`<span class="spinner" aria-hidden="true"></span>${revision ? '正在生成复盘反馈…' : '正在生成追问…'} ${service.coachProvider?.().mode==='compatible'?'模型响应可能需要 1–3 分钟，请保持服务开启，无需重复提交。':''}`);
  } else if (stage.endsWith('_failed')) {
    body = info(h(record.failureMessage || '生成失败，已保存本阶段作答。可以在同一练习重试。'), 'error') +
      button('重试生成', 'retry', 'button primary', working || (online && !record.retryable) ? 'disabled' : '') +
      (record.failureCode==='provider_auth' ? ' '+link('前往设置重新认证', 'settings', 'quiet-link') : '') +
      (record.answers[phase]?.text ? '<details><summary>查看已保存的作答</summary><p>'+h(record.answers[phase].text)+'</p></details>' : '');
  } else if (mode === 'mock' && voiceUnavailable && !active && !working) {
    body = info(h(service.asrMessage()) + ' 请结束本轮后使用文字练习，或配置转写后重启服务。', 'error') +
      button('结束本轮', 'abandon', 'button secondary');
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
      ${button('语音', 'input-voice', 'switch', `aria-pressed="${method === 'voice'}" ${active || working || voiceUnavailable ? 'disabled' : ''}`)}
      </div>
      ${voiceUnavailable ? `<p class="small muted">${h(service.asrMessage())} 你可以继续用文字作答。</p>` : ''}
      ${method === 'voice' ? `<div class="voice-controls">
        ${active ? button('停止并转写', 'stop-recording', 'button secondary') + button('取消录音', 'cancel-recording', 'text-button') :
          working ? '<span>正在处理录音…</span>' : button('开始录音', 'record') +
          ((mic.clips.has(key) && !mic.clips.get(key).transcribed || online && record.clips?.[phase]?.status==='failed') ? button('重试转写', 'retry-audio', 'text-button') : '')}
        <p class="small muted">使用本机离线转写；录音仅在本机处理，成功后移除原音，失败暂存最多约一小时（服务运行时清理），文本可编辑。</p></div>` : ''}
      <form data-form="answer"><label class="answer-label" for="answer-text">${method === 'voice' ? '转写与编辑' : '你的回答'}</label>
      <textarea id="answer-text" name="answer" rows="7" maxlength="8000" required placeholder="先讲结论，再解释理由和适用条件。" ${active || working ? 'disabled' : ''}>${h(text)}</textarea>
      <div class="form-end"><span class="small muted" id="draft-status" role="status">${text ? '草稿已保存在本浏览器' : '输入后自动保存草稿'}</span>
        <button type="submit" class="button primary" ${active || working || !text.trim() ? 'disabled' : ''}>提交${heading} <span aria-hidden="true">→</span></button></div></form>`;
  }
  return `<section class="panel answer jump-target" id="answer" tabindex="-1" aria-labelledby="stage-title">
    <header class="reading-head"><p class="overline">${revision ? '第 2 段 · 追问与重答' : '第 1 段 · 独立初答'}</p><h2 id="stage-title" tabindex="-1">${heading}</h2></header>
    ${revision ? recoveredDrafts(record,['initial']) : ''}
    ${revision ? `<aside class="followup"><h3>追问</h3><p class="small muted">${h(coachLabel(recordCoach(record, 'initial', online)))}</p><p>${h(record.followup)}</p></aside>` : ''}
    ${online ? `<p class="small muted">${h(activeCoachNotice(service.coachProvider()))}</p>` : '<p class="small muted">仅规则演示，不调用真实模型。</p>'}
    ${online && (!record.groupId || stage.endsWith('_failed')) && !active && !working && !stage.endsWith('_running') && (mode!=='mock'||stage.endsWith('_failed')) ? button('结束练习并保留记录','end-practice','text-button') : ''}
    ${body}${mode === 'mock' && !voiceUnavailable ? cameraPanel(camera) : ''}${message ? info(h(message), 'error') : ''}
    ${button('↑ 回到题目', 'to-question', 'text-button mobile-jump')}
  </section>`;
}

export function practicePage(record, state) {
  const group = record.groupId && service.getGroup(record.groupId);
  const position = group ? group.records.findIndex(item => item.id === record.id) + 1 : 0;
  return `${link('← 练习首页', '', 'back-link')}${title(modes[record.mode][0], '', '专业面试 · 练习中')}
  ${learningLayout('答题', `${badge(record.interviewTrack)}
  ${group ? `<div class="section-line group-progress"><p>本场第 ${position} / ${group.size} 题</p>
    ${link('查看本场进度', 'group-review/' + group.id, 'quiet-link')}</div>` : ''}
  <ol class="steps" aria-label="练习进度"><li ${phaseOf(record) === 'initial' ? 'aria-current="step"' : ''}>初答</li><li ${phaseOf(record) === 'revision' ? 'aria-current="step"' : ''}>追问与重答</li><li>复盘</li></ol>
  ${sectionNav([['question', '题面'], ...(record.question.material ? [['question-material', '材料']] : []), ['answer', '作答']])}
  <div class="practice-grid">${questionPanel(record.question)}${answerPanel(record, state)}</div>`)}`;
}
