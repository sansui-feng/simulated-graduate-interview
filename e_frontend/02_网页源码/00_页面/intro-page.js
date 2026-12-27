import { campusBackground } from '../01_视觉样式/campus-backgrounds.js';
import { schoolThemes } from '../01_视觉样式/school-themes.js';
import { campusPrograms } from '../03_服务适配/target-programs.js';
import { h } from './page-elements.js';

const introKey = 'jingwei-intro-seen-v1';
let seenInSession = false;

export function showFirstVisit() {
  if (seenInSession) return false;
  try { return !localStorage.getItem(introKey); }
  catch { return true; }
}

export function dismissIntro() {
  seenInSession = true;
  try { localStorage.setItem(introKey, '1'); }
  catch { /* The current session can still enter the app. */ }
}

const campuses = Object.entries(campusPrograms).map(([id, campus]) => ({
  id, ...schoolThemes[id], programs: campus.programs.map(([name]) => name)
}));

const practiceModes = [
  ['随机练习', '从一题开始。', '按题号指定一题，也可以直接随机抽题。', ['随机抽题', '提交初答', '接收追问']],
  ['专题训练', '沿着章节练。', '选科目、章、语言和题型，集中补齐薄弱处。', ['宏观经济学', '总需求', '经典模型']],
  ['模拟面试', '先适应现场的节奏。', '限时思考与语音作答。Studio 的语音转写需本机模型。', ['思考 30 秒', '语音作答', '限时重答']]
];

export function introPage() {
  return `<header class="intro-nav"><a href="#/intro" aria-label="经纬·问鼎介绍">经纬·问鼎</a>
    <button type="button" data-intro-exit="home">直接进入</button></header>
  <main id="main" class="intro-main" tabindex="-1">
    <section class="intro-hero intro-campus" data-campus-background aria-labelledby="intro-title">
      <div class="intro-copy">
        <p>经纬·问鼎 · 经管保研面试陪练</p>
        <h1 id="intro-title" tabindex="-1">从容入场，<br>开口有度。</h1>
        <p class="intro-deck">在走进面试室之前，把专业知识练成自己的表达。</p>
        <button class="intro-cta" type="button" data-intro-exit="practice">开始练一题 <span aria-hidden="true">→</span></button>
        <button class="intro-discover" type="button" data-intro-scroll>看看怎么练 <span aria-hidden="true">↓</span></button>
      </div>
    </section>

    <section id="intro-schools" class="intro-modes intro-schools" aria-labelledby="intro-schools-title">
      <div data-intro-reveal><p class="intro-eyebrow">目标院校与项目</p>
        <h2 id="intro-schools-title" tabindex="-1">你的目标，由你选择。</h2>
        <p>清北复交人中大，内置 26 个目标项目。学校和项目也可以自定义。</p>
      </div>
      <div class="intro-controls" aria-label="切换校园">
        ${campuses.map((campus, i) => `<button type="button" data-campus-index="${i}" aria-pressed="${i === 0}">${h(campus.short)}</button>`).join('')}
      </div>
      <div class="intro-school-track" tabindex="0" role="region" aria-label="校园图集，可左右滑动">
        ${campuses.map(campus => {
          const { url } = campusBackground({ target: campus.name, theme: campus.id });
          return `<article class="intro-school-slide">
            <img src="${h(url)}" alt="${h(campus.name)}院系景观" loading="lazy" decoding="async" width="1200" height="720">
            <div class="intro-school-caption"><h3>${h(campus.name)}</h3><p>${campus.programs.map(h).join(' · ')}</p></div>
          </article>`;
        }).join('')}
      </div>
    </section>

    <section id="intro-method" class="intro-feature intro-method" aria-labelledby="intro-method-title">
      <div class="intro-feature-copy" data-intro-reveal>
        <p class="intro-eyebrow">问答设计</p>
        <h2 id="intro-method-title">每一次追问，<br>都让答案更进一步。</h2>
        <p>先独立作答，再接一次针对性的追问。重答后看见哪里跳了步，哪些前提值得补。</p>
      </div>
      <figure class="intro-dialogue">
        <figcaption>追问示例 · IS–LM 财政扩张</figcaption>
        <p data-intro-reveal><b>题目</b><span>政府增加购买，产出和投资会怎么变？</span></p>
        <p data-intro-reveal><b>你的初答</b><span>产出会上升，但私人投资可能被挤出。</span></p>
        <p data-intro-reveal><b>教练追问</b><span>如果央行稳住利率，刚才的结论会怎样改变？</span></p>
        <p data-intro-reveal><b>你的重答</b><span>如果利率没有上升，利率上升所造成的挤出就会减弱。我会先交代央行如何应对。</span></p>
      </figure>
    </section>

    <section class="intro-feature intro-practice" aria-labelledby="intro-modes-title">
      <div class="intro-feature-copy" data-intro-reveal><p class="intro-eyebrow">练习模式</p>
        <h2 id="intro-modes-title">按今天的需要练。</h2>
        <p>从随手抽一题，到按章补弱点，再到在限时内完成一次模拟。</p>
      </div>
      <div data-intro-reveal>
        <div class="intro-controls" aria-label="练习模式预览">
          ${practiceModes.map(([name], i) => `<button type="button" data-mode-index="${i}" aria-pressed="${i === 0}">${name}</button>`).join('')}
        </div>
        ${practiceModes.map(([name, title, body, steps], i) => `<article class="intro-dialogue intro-mode-preview" ${i ? 'hidden' : ''}>
          <small>${name}界面示例</small><h3>${title}</h3><p>${body}</p>
          <ul class="intro-preview-steps">${steps.map(step => `<li>${step}</li>`).join('')}</ul></article>`).join('')}
      </div>
    </section>

    <section class="intro-modes intro-tracks" aria-labelledby="intro-tracks-title">
      <div data-intro-reveal><p class="intro-eyebrow">专硕与学硕</p><h2 id="intro-tracks-title">同一道题，两种答法。</h2>
        <p>以贷款贴息为例，专硕和学硕会沿着不同的思路追问。</p></div>
      <div class="intro-duo">
        <article class="intro-dialogue" data-intro-reveal><h3>专硕 · 决策与约束</h3><p>如果你是财务负责人，依据什么决定该不该扩产？</p></article>
        <article class="intro-dialogue" data-intro-reveal><h3>学硕 · 机制与检验</h3><p>怎样区分贴息的投资效应和同期订单变化带来的影响？</p></article>
      </div>
    </section>

    <section class="intro-feature intro-progress" aria-labelledby="intro-progress-title">
      <div class="intro-feature-copy" data-intro-reveal><p class="intro-eyebrow">练习进度</p>
        <h2 id="intro-progress-title">每练一题，<br>都看得见积累。</h2>
        <p>300 道题的进度随练习更新。每天可以练一道新题或复练旧题，按自己的计划完成周目标。</p>
      </div>
      <figure class="intro-dialogue intro-progress-preview" data-intro-reveal>
        <figcaption>练习面板示例</figcaption>
        <div class="intro-progress-metric"><strong>42</strong><span>／300 题已做</span></div>
        <progress value="42" max="300" aria-label="题库进度示例，已做 42 题"></progress>
        <p><b>今天练什么</b><span>练一道新题 · 复练一道旧题</span></p>
        <p><b>本周目标</b><span>已完成 2／3 场</span></p>
      </figure>
    </section>

    <section class="intro-modes intro-recap" aria-labelledby="intro-recap-title">
      <div data-intro-reveal><p class="intro-eyebrow">复盘与重练</p><h2 id="intro-recap-title">练完知道下一步。</h2>
        <p>看一条最值得改的建议，安排下次重练，再对照两次答法。命中相关来源时，还可展开资料与财经视频。</p></div>
      <div class="intro-duo">
        <article class="intro-dialogue" data-intro-reveal><h3>上次重答</h3><p>产出和利率会上升，私人投资会被挤出。</p></article>
        <article class="intro-dialogue" data-intro-reveal><h3>本次重答</h3><p>在短期价格固定、货币供给不变时，利率上升会挤出部分投资。若央行稳住利率，结论会改变。</p></article>
      </div>
      <div class="intro-next" data-intro-reveal><b>下次练习重点</b><p>先交代政策约束，再解释结论成立的条件。</p>
        <button class="intro-cta" type="button" data-intro-exit="practice">开始练一题 <span aria-hidden="true">→</span></button></div>
    </section>
  </main>`;
}

function bindPreviews(root) {
  const track = root.querySelector('.intro-school-track');
  const slides = [...track.children];
  const schools = [...root.querySelectorAll('[data-campus-index]')];
  const offset = slide => slide.offsetLeft - slides[0].offsetLeft;
  const select = (buttons, index) => buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  schools.forEach((button, i) => button.addEventListener('click', () => {
    track.scrollTo({ left: offset(slides[i]), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }));
  track.addEventListener('scroll', () => {
    const nearest = slides.reduce((best, slide, i) =>
      Math.abs(track.scrollLeft - offset(slide)) < Math.abs(track.scrollLeft - offset(slides[best])) ? i : best, 0);
    select(schools, nearest);
  }, { passive: true });
  const modes = [...root.querySelectorAll('[data-mode-index]')];
  const previews = [...root.querySelectorAll('.intro-mode-preview')];
  modes.forEach((button, i) => button.addEventListener('click', () => {
    select(modes, i);
    previews.forEach((preview, j) => { preview.hidden = i !== j; });
  }));
}

export function animateIntro(root) {
  bindPreviews(root);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) {
      entry.target.classList.add('intro-visible');
      observer.unobserve(entry.target);
    }
  }, { threshold: .12 });
  root.querySelector('.intro-main').classList.add('intro-animated');
  root.querySelectorAll('[data-intro-reveal]').forEach(element => observer.observe(element));
  return () => observer.disconnect();
}
