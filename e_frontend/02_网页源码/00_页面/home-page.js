import { getTheme } from '../01_视觉样式/school-themes.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';
import { button, h, link, modes } from './page-elements.js';
import { planCard } from './schedule-panel.js';
import { progress, progressCard, recordList } from './progress-panel.js';

export function homePage(settings) {
  const data = progress(service.list(),settings,service.listGroups());
  const theme = getTheme(settings);
  const mottoLabel = theme.mottoLabel ?? '校训';
  const themeLabel = theme.name === settings.target ? mottoLabel : theme.name + ' · ' + mottoLabel;
  const unfinished = data.records.find(r => !['complete', 'abandoned'].includes(r.stage));
  const saved = service.getReview().length;
  const primary = unfinished ? link('继续练习 <span aria-hidden="true">→</span>', 'session/' + unfinished.id, 'button primary') :
    saved ? link('进入待重练 <span aria-hidden="true">→</span>', 'growth/saved', 'button primary') :
    button('开始练习 <span aria-hidden="true">→</span>', 'random', 'button primary');
  return `<div class="home-lead">
    <section class="hero">
      <p class="overline">经管保研 · 专业面试</p>
      <h1 tabindex="-1">经金面试陪练</h1>
      <p class="hero-copy">从一道专业题开始，练会把结论、逻辑和条件讲清楚。</p>
      <p class="target"><span aria-hidden="true">◎</span> 目标院校 <strong>${h(settings.target || '待设置')}</strong></p>
      ${primary}
      ${theme.motto ? `<div class="school-identity">
        <div><p class="school-identity-name">${h(themeLabel)}</p><p class="school-motto">${h(theme.motto)}</p></div>
        <a href="${h(theme.reference)}" target="_blank" rel="noopener noreferrer">官方校徽资料 ↗</a>
      </div>` : ''}

    </section>
    ${progressCard(data, settings)}
  </div>
  ${planCard(service.getScheduleOverview())}
  <section class="home-modes"><div class="section-line"><div><h2>选择练习方式</h2><p class="muted">同一轮练习包含初答、追问和重答。</p></div><span class="bank-count">${service.countQuestions()} 道中英文题目</span></div>
    <div class="mode-grid">${Object.entries(modes).map(([key, [name, icon, description]]) => `
      <a class="panel mode-card" href="#/choose/${key}"><span class="mode-icon" aria-hidden="true">${icon}</span>
      <h3>${name}</h3><p>${description}</p><span class="mode-arrow" aria-hidden="true">→</span></a>`).join('')}</div>
  </section>
  <section class="panel recent"><div class="section-line"><h2>最近练习</h2>${link('全部记录 →', 'growth', 'quiet-link')}</div>
    ${recordList(data.records.filter(r => r.stage !== 'abandoned').slice(0, 4), '完成第一轮后，可以在这里回看。')}</section>`;
}
