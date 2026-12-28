import { getTheme, targetSchool, themeFor } from '../01_视觉样式/school-themes.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, link, modes } from './page-elements.js';
import { schoolCrest } from './school-identity.js';
import { routineCard } from './review-center.js';
import { bankProgressCard } from './question-bank-progress.js';
import { planCard } from './schedule-panel.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function homePage(settings) {
  const groups = service.listGroups();
  const data = progress(service.list(), settings, groups);
  const id = themeFor(settings) === 'custom' ? 'custom' : targetSchool(settings.target);
  const identity = getTheme({ ...settings, theme: id });
  const crest = schoolCrest(id, identity.name);
  const betweenQuestions = new Set(groups.filter(group => !group.endedAt && group.completed.length < group.size)
    .map(group => group.records.at(-1)?.id));
  const unfinished = data.records.find(record => !['complete', 'abandoned'].includes(record.stage) ||
    (record.stage === 'complete' && betweenQuestions.has(record.id)));
  const resumeRoute = unfinished ? (unfinished.stage === 'complete' ? 'review/' : 'session/') + unfinished.id : '';
  const primary = unfinished ? link('继续练习 <span aria-hidden="true">→</span>', resumeRoute, 'button primary') :
    button('开始练习 <span aria-hidden="true">→</span>', 'choose-mode', 'button primary', 'aria-haspopup="dialog"');
  const choices = Object.entries(modes).map(([key, [name, icon, description]]) => `
    <a class="panel mode-card" href="#/choose/${key}"><span class="mode-icon" aria-hidden="true">${icon}</span>
    <h3>${name}</h3><p>${key === 'mock' && !service.asrAvailable() ? '口答暂不可用：需启用本机语音转写。' : description}</p><span class="mode-arrow" aria-hidden="true">→</span></a>`).join('');
  return `<section class="hero" data-campus-background>
    <div class="hero-body">
      <p class="overline">经管保研 · 专业面试</p>
      <h1 tabindex="-1">经纬·问鼎</h1>
      <p class="hero-copy">练习用一段完整口答讲清结论、理由和条件。</p>
      ${primary}
    </div>
    <div class="school-identity">
      ${crest}
      <div><p class="school-identity-name">目标院校</p><p class="school-target-name">${h(settings.target || '待设置')}</p>
      <p class="school-target-program">${settings.targetProgram ? h(settings.targetProgram) : link('选择目标项目', 'settings', 'school-project-link')}</p>
      ${identity.motto ? `<p class="school-motto">${h(identity.mottoLabel ? identity.mottoLabel + ' · ' : '')}${h(identity.motto)}</p>` : ''}</div>
    </div>
  </section>
  ${bankProgressCard(data.records)}
  ${routineCard(data, settings, groups)}
  <div class="home-overview">${progressCard(data, settings)}${planCard(service.getScheduleOverview(), settings.schedule)}</div>
  <section class="home-modes"><div class="section-line"><div><h2>选择练习方式</h2><p class="muted">同一轮练习包含初答、追问和重答。</p></div><span class="bank-count">${service.countQuestions()} 道中英文题目</span></div>
    <div class="mode-grid">${choices}</div>
  </section>
  <dialog class="mode-dialog" id="mode-dialog" aria-labelledby="mode-dialog-title">
    <div class="section-line"><h2 id="mode-dialog-title">选择练习方式</h2>
      <form method="dialog"><button type="submit" class="button secondary">取消</button></form>
    </div>
    <div class="mode-grid">${choices}</div>
  </dialog>
  <section class="panel recent"><div class="section-line"><h2>最近练习</h2>${link('全部记录 →', 'review/history', 'quiet-link')}</div>
    ${recordList(data.records.filter(r => r.stage !== 'abandoned').slice(0, 4), '完成第一轮后，可以在这里回看。', data.zone)}</section>`;
}
