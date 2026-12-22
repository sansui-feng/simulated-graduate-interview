import { getTheme, targetSchool, themeFor } from '../01_视觉样式/school-themes.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, link, modes } from './page-elements.js';
import { schoolCrest } from './school-identity.js';
import { planCard } from './schedule-panel.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function homePage(settings) {
  const data = progress(service.list(), service.listGroups(), settings);
  const id = themeFor(settings) === 'custom' ? 'custom' : targetSchool(settings.target);
  const identity = getTheme({ ...settings, theme: id });
  const crest = schoolCrest(id, identity.name);
  const unfinished = data.records.find(r => !['complete', 'abandoned'].includes(r.stage));
  const saved = service.getReview().length;
  const primary = unfinished ? link('继续练习 <span aria-hidden="true">→</span>', 'session/' + unfinished.id, 'button primary') :
    saved ? link('进入待重练 <span aria-hidden="true">→</span>', 'growth/saved', 'button primary') :
    button('开始练习 <span aria-hidden="true">→</span>', 'random', 'button primary');
  return `<section class="hero">
    <div class="hero-body">
      <p class="overline">经管保研 · 专业面试</p>
      <h1 tabindex="-1">经金面试陪练</h1>
      <p class="hero-copy">练习用一段完整口答讲清结论、理由和条件。</p>
      ${primary}
    </div>
    <div class="school-identity">
      ${crest}
      <div><p class="school-identity-name">目标院校</p><p class="school-target-name">${h(settings.target || '待设置')}</p>
      ${identity.motto ? `<p class="school-motto">${h(identity.mottoLabel ? identity.mottoLabel + ' · ' : '')}${h(identity.motto)}</p>` : ''}</div>
    </div>
  </section>
  <div class="home-overview">${progressCard(data, settings)}${planCard(service.getScheduleOverview(), settings.schedule)}</div>
  <section class="home-modes"><div class="section-line"><div><h2>选择练习方式</h2><p class="muted">同一轮练习包含初答、追问和重答。</p></div><span class="bank-count">${service.countQuestions()} 道中英文题目</span></div>
    <div class="mode-grid">${Object.entries(modes).map(([key, [name, icon, description]]) => `
      <a class="panel mode-card" href="#/choose/${key}"><span class="mode-icon" aria-hidden="true">${icon}</span>
      <h3>${name}</h3><p>${description}</p><span class="mode-arrow" aria-hidden="true">→</span></a>`).join('')}</div>
  </section>
  <section class="panel recent"><div class="section-line"><h2>最近练习</h2>${link('全部记录 →', 'growth', 'quiet-link')}</div>
    ${recordList(data.records.filter(r => r.stage !== 'abandoned').slice(0, 4), '完成第一轮后，可以在这里回看。', data.zone)}</section>`;
}
