import { setup } from './interview-track.js';
import { coachLabel, activeCoachNotice } from '../03_服务适配/coach-label.js';
import { practiceService as service, online } from '../03_服务适配/practice-service.js';
import { maxQuestionsPerSession } from '../03_服务适配/study-schedule.js';
import { cameraPanel } from './camera-panel.js';
import { topicPanel } from './topic-panel.js';
import { button, h, link, modes, option, title } from './page-elements.js';

export function practiceSetupPage(mode, questionId, filters, mic, camera) {
  const [name, , description] = modes[mode];
  const replay = mode === 'mock' ? service.getQuestion(questionId) : null;
  const count = service.drawCount(mode === 'topic' ? filters : {});
  const availableSizes = Array.from({ length: Math.min(maxQuestionsPerSession, count) }, (_, index) => index + 1);
  const picked = String(Math.min(filters.questionCount, availableSizes.at(-1) ?? 1));
  const voiceUnavailable = !service.asrAvailable();
  if (mode === 'mock' && voiceUnavailable) {
    return `${link('← 返回首页', '', 'back-link')}${title(name, '', '开始一轮练习')}
      <section class="panel form-panel" aria-labelledby="voice-unavailable">
        <h2 id="voice-unavailable">模拟口答暂不可用</h2><p>${h(service.asrMessage())}</p>
        <p class="muted">不会开启麦克风或代填答案。你仍可用文字完成初答、追问和重答。</p>
        <div class="actions">${link('开始随机文字练习', 'choose/random', 'button primary')}${link('选择专题练习', 'choose/topic')}</div>
      </section>`;
  }
  const thinkingOptions = [0, 15, 30, 45, 60, 90];
  return `${link('← 返回首页', '', 'back-link')}${title(name, description, '开始一轮练习')}
  <form class="panel form-panel ${mode === 'topic' ? 'topic-form' : ''}" data-form="choose" data-mode="${mode}">
    ${setup(mode, service.listQuestions())}
    ${mode === 'topic' ? topicPanel(filters) : ''}
    ${mode === 'random' ? `<h2>从题库随机抽题</h2><p class="muted">${service.countQuestions()} 道题涵盖经典模型、概念辨析、财经材料和数据判断，当前可随机抽取 ${count} 题。</p>` : ''}
    ${mode !== 'mock' && voiceUnavailable ? `<p class="small muted">${h(service.asrMessage())} 本场可用文字作答。</p>` : ''}
    ${mode === 'mock' ? `<h2>面试设置</h2><p class="muted">使用本机离线转写；停录并识别成功后自动提交。</p>
    ${replay ? `<p>同题重练 · ${h(replay.topic)}</p>` : ''}
    <div class="filters time-fields">
      <label>初答思考时间 <select name="initialThinking">${thinkingOptions.map(seconds => option(String(seconds), seconds + ' 秒', String(filters.initialThinking))).join('')}</select></label>
      <label>重答思考时间 <select name="revisionThinking">${thinkingOptions.map(seconds => option(String(seconds), seconds + ' 秒', String(filters.revisionThinking))).join('')}</select></label>
      <label>初答时限（秒） <input name="initialSeconds" type="number" min="5" max="300" value="${filters.initialSeconds}" required></label>
      <label>重答时限（秒） <input name="revisionSeconds" type="number" min="5" max="300" value="${filters.revisionSeconds}" required></label></div>
    <div class="actions">${button(mic.pending ? '正在检查…' : '检查麦克风', 'check-mic', 'button secondary', mic.pending || voiceUnavailable ? 'disabled' : '')}
      <span class="small" id="mic-status">${mic.checked ? '麦克风可用' : '进场前请检查麦克风'}</span></div>${cameraPanel(camera)}` : ''}
    ${mode !== 'mock' && count ? `<label class="question-count">本场题量 <select name="questionCount">
      ${availableSizes.map(size => option(String(size), size + ' 题', picked)).join('')}</select></label>` : ''}
    ${online ? '' : `<details class="demo-control"><summary>演示选项</summary><label class="check"><input type="checkbox" name="failOnce" ${filters.failOnce ? 'checked' : ''}> 首次生成复盘时模拟一次错误</label></details>`}
    <p class="small muted">${online ? h(coachLabel(service.coachProvider()) + "。"+activeCoachNotice(service.coachProvider())) : "仅规则演示，不调用真实模型。"}</p>
    <div class="form-end"><button class="button primary" id="start-practice" ${mode === 'mock' && (!mic.checked || voiceUnavailable) || (mode === 'topic' || mode === 'mock' && !replay) && !count ? 'disabled' : ''}>开始练习 <span aria-hidden="true">→</span></button></div>
  </form>`;
}
