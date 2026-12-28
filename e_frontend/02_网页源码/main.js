import { animateIntro, dismissIntro, introPage, showFirstVisit } from './00_页面/intro-page.js';
import './01_视觉样式/intro.css';
import { setCampusBackground } from './01_视觉样式/campus-backgrounds.js';
import { bindModelRevisionGate } from './02_交互流程/model-revision-flow.js';
import { loadModelSettings } from './00_页面/model-settings.js';
import './01_视觉样式/interview-track.css';
import { afterSetupRender } from './00_页面/interview-track.js';
import { createLearningController } from './00_页面/learning-extension.js';
import './01_视觉样式/learning-extension.css';
import './01_视觉样式/theme.css';
import './01_视觉样式/base.css';
import './01_视觉样式/components.css';
import './01_视觉样式/pages.css';
import './01_视觉样式/settings.css';


import { applyTheme } from './01_视觉样式/school-themes.js';
import { homePage } from './00_页面/home-page.js';
import { practiceSetupPage } from './00_页面/practice-setup-page.js';
import { practicePage } from './00_页面/practice-page.js';
import { groupReviewPage } from './00_页面/group-review-page.js';
import { reviewCenter } from './00_页面/review-center.js';
import './01_视觉样式/review-center.css';
import { reviewPage } from './00_页面/review-page.js';
import { growthPage } from './00_页面/growth-page.js';
import { settingsPage } from './00_页面/settings-page.js';
import { coachLabel } from './03_服务适配/coach-label.js';
import { h, info, link, modes, title } from './00_页面/page-elements.js';
import { bindCameraFlow } from './02_交互流程/camera-flow.js';
import { bindSectionFlow } from './02_交互流程/section-flow.js';
import { bindSettingsFlow } from './02_交互流程/settings-flow.js';
import { bindScheduleFlow } from './02_交互流程/schedule-flow.js';
import { bindPracticeFlow } from './02_交互流程/practice-flow.js';
import { createInterviewFlow } from './02_交互流程/interview-flow.js';
import { createRecordingFlow } from './02_交互流程/recording-flow.js';
import { practiceService as service, online } from './03_服务适配/practice-service.js';

const app = document.querySelector('#app');
const pending = new Set();
let message = '';
let introActive = false;
let stopIntro;

const current = () => location.hash.slice(2).split('/');
const isCurrent = id => current()[0] === 'session' && current()[1] === id;
const navigate = route => { location.hash = '#/' + route; };
const learning = createLearningController(app,{online,isVisible:id=>{const [route,argument]=current();return ['session','review'].includes(route)&&argument===id},onVisibilityChange:()=>sections.refresh()});

function clearError() {
  message = '';
}

function render({ focus } = {}) {
  const [route, argument, questionId] = current();
  const settings = service.getSettings();
  stopIntro?.();
  stopIntro = undefined;
  if (route === 'intro' && introActive) {
    app.innerHTML = introPage();
    stopIntro = animateIntro(app);
    if (focus) app.querySelector(focus)?.focus({ preventScroll: true });
    return;
  }
  const storageNotice = service.getStorageNotice?.();
  const record = ['session', 'review'].includes(route) ? service.get(argument) : null;
  camera.stopIfLeaving();
  applyTheme(settings);
  let page;
  if (route === 'choose') {
    page = practiceSetupPage(modes[argument] ? argument : 'random', questionId, practice.filters, recording.state, camera.state);
  } else if (route === 'review' && (!argument || argument === 'history')) page = reviewCenter(settings, argument === 'history', questionId);
  else if (route === 'growth' && argument === 'saved') { navigate('review'); return; }
  else if (route === 'growth') page = growthPage(settings, argument, practice.bankFilters);
  else if (route === 'settings') page = settingsPage(settings);
  else if (route === 'group-review') page = groupReviewPage(service.getGroup(argument));
  else if (route === 'session' && record?.stage === 'complete') {
    const group = record.groupId && service.getGroup(record.groupId);
    navigate(group && group.completed.length === group.size ? 'group-review/' + group.id : 'review/' + argument);
    return;
  }
  else if (route === 'session' && record && record.stage !== 'abandoned') {
    page = practicePage(record, { mic: recording.state, pending, inputs: practice.inputs, message, interview: interview.state, camera: camera.state });
  } else if (route === 'review' && record?.stage === 'complete') page = reviewPage(record);
  else if (route === 'session' || route === 'review') page = title('找不到这轮练习', '它可能来自另一台设备，或已被结束。') + link('返回首页', '');
  else page = homePage(settings);
  const section = route === 'group-review' ? 'review' : ['growth', 'settings', 'review'].includes(route) ? route : '';
  app.innerHTML = `<header class="site-header"><div class="shell topbar"><a class="brand" href="#/"><span class="brand-mark" aria-hidden="true">经</span><span>经纬·问鼎</span></a>
    <nav aria-label="主导航">${Object.entries({ '': '练习', review: '复盘', growth: '成长', settings: '设置' }).map(([key, name]) =>
      `<a href="#/${key}" ${key === section ? 'aria-current="page"' : ''}>${name}</a>`).join('')}</nav></div></header>
    <aside class="shell practice-reminder" id="practice-reminder" aria-label="练习提醒" hidden></aside>
    <main id="main" class="shell main" tabindex="-1">${storageNotice ? info(h(storageNotice), 'error') : ''}${page}</main>
    <footer class="shell footer"><span>经纬·问鼎</span><span data-coach-status>${online ? h('本机 HTTP · ' + coachLabel(service.coachProvider())) : '本地演示 · 同设备记录'}</span></footer>`;
  learning.mount(record, route);
  if (route === 'choose') afterSetupRender();
  if (route === 'settings' && online) void loadModelSettings(app, modelGate.applied);
  app.querySelectorAll('[data-campus-background]').forEach(element => setCampusBackground(element, settings));
  if (focus) document.querySelector(focus)?.focus({ preventScroll: true });
  camera.attach();
  schedule.refresh();
  sections.refresh();
}

function focusStage() {
  render({ focus: '#stage-title' });
  document.querySelector('#answer')?.scrollIntoView({ block: 'nearest' });
  if (current()[0] === 'session') interview.sync(practice.currentRecord(), { autoRead: true });
}

function showError(error) {
  message = error?.name === 'NotAllowedError' ? '麦克风权限未开启。请在浏览器地址栏允许访问后再试。' :
    error?.name === 'NotFoundError' ? '未找到麦克风，请连接设备后再试。' :
    error?.message || '操作失败，请重试。';
  if (current()[0] === 'choose') {
    const form = document.querySelector('[data-form="choose"]');
    form?.querySelector('.notice.error')?.remove();
    form?.querySelector('.form-end')?.insertAdjacentHTML('beforebegin', info(h(message), 'error'));
  } else if (current()[0] === 'session') {
    render({ focus: '#stage-title' });
  } else {
    document.querySelector('main')?.insertAdjacentHTML('afterbegin', info(h(message), 'error'));
  }
}

const modelGate = online && bindModelRevisionGate({
  app,service,render,
  pause(){interview.dispose();recording.dispose();recording.state.checked=false;}
});

const view = { current, isCurrent, navigate, render, focusStage, showError, clearError };
const recording = createRecordingFlow(view, pending);
const interview = createInterviewFlow(view, recording);
const practice = bindPracticeFlow(app, view, recording, interview, pending);
const schedule = bindScheduleFlow(app, view);
const sections = bindSectionFlow(app);
const camera = bindCameraFlow(app, {
  render,
  inScope() {
    const [route, argument] = current();
    if (route === 'choose') return argument === 'mock';
    if (route !== 'session') return false;
    const record = service.get(argument);
    return record?.mode === 'mock' && !['complete', 'abandoned'].includes(record.stage);
  }
});

function revealSchedule() {
  if (current().join('/') !== 'settings/plan') return;
  const plan = document.querySelector('#practice-plan');
  plan?.scrollIntoView({ block: 'start' });
  plan?.querySelector('h2')?.focus({ preventScroll: true });
}

function enter() {
  clearError();
  interview.stopIfLeaving();
  recording.stopIfLeaving();
  window.scrollTo(0, 0);
  render({ focus: 'h1' });
  revealSchedule();
  const record = current()[0] === 'session' ? practice.currentRecord() : null;
  if (record?.stage.endsWith('_running')) void practice.runGeneration(record);
  else recover(record);
}
bindSettingsFlow(app);
app.addEventListener('click', event => {
  const exit = event.target.closest('[data-intro-exit]');
  if (exit) {
    introActive = false;
    history.replaceState(null, '', exit.dataset.introExit === 'practice' ? '#/choose/random' : '#/');
    enter();
  } else if (event.target.closest('[data-intro-scroll]')) {
    const section = app.querySelector('#intro-schools');
    section.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    section.querySelector('h2').focus({ preventScroll: true });
  }
});
window.addEventListener('hashchange', enter);
window.addEventListener('pageshow', event => { if (event.persisted) enter(); });
window.addEventListener('pagehide', interview.dispose);
window.addEventListener('pagehide', recording.dispose);
window.addEventListener('pagehide', learning.dispose);
document.querySelector('.skip').addEventListener('click', event => {
  event.preventDefault();
  document.querySelector('#main')?.focus();
});
function recover(record){
  const phase=record?.stage==='awaiting_initial'?'initial':record?.stage==='awaiting_revision'?'revision':null;
  const clip=phase&&record?.clips?.[phase];
  if(online && record?.mode==='mock' && clip && service.audioMayResume(record.id,phase) && !['failed','expired'].includes(clip.status))void recording.retryAudio(record);else interview.sync(record);
}
async function boot(){
  if(online)try{await service.bootstrap()}catch(error){if(error.code==='model_config_changed'){modelGate.changed();return;}app.textContent='本机后端未连接，请从双击启动器打开，或加 ?demo 查看纯前端演示。';return}
  if (!current()[0] && showFirstVisit()) {
    dismissIntro();
    if (!service.list().length) {
      introActive = true;
      history.replaceState(null, '', '#/intro');
    }
  } else if (current()[0] === 'intro') {
    history.replaceState(null, '', '#/');
  }
  render();revealSchedule();
  const existing=current()[0]==='session'?practice.currentRecord():null;
  if(existing?.stage.endsWith('_running'))void practice.runGeneration(existing);else recover(existing);
}
boot();
