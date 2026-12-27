import { crestUrls } from '../01_视觉样式/school-crests.js';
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

const extendedCrests = import.meta.glob('../01_视觉样式/00_院校校徽/01_首访扩展/*.webp',
  { eager: true, query: '?inline', import: 'default' });
const outerSchools = [
  ['zju', '浙江大学'], ['nju', '南京大学'], ['ustc', '中国科学技术大学'], ['whu', '武汉大学'],
  ['nankai', '南开大学'], ['sufe', '上海财经大学'], ['cufe', '中央财经大学'], ['hust', '华中科技大学'],
  ['xjtu', '西安交通大学'], ['xmu', '厦门大学'], ['buaa', '北京航空航天大学'], ['hit', '哈尔滨工业大学']
].map(([id, name]) => ({
  name, url: extendedCrests['../01_视觉样式/00_院校校徽/01_首访扩展/' + id + '.webp']
}));

function crestMark({ name, url }) {
  return `<span class="intro-crest" role="img" aria-label="${h(name)}校徽" style="--crest-image:url('${h(url)}')"></span>`;
}

function crestRing(schools, name, radius, phase = -90) {
  return `<div class="intro-orbit intro-orbit-${name}">${schools.map((school, i) => {
    const angle = (phase + i * 360 / schools.length) * Math.PI / 180;
    const x = (50 + radius * Math.cos(angle)).toFixed(3);
    const y = (50 + radius * Math.sin(angle)).toFixed(3);
    return `<span class="intro-orbit-position" style="left:${x}%;top:${y}%">${crestMark(school)}</span>`;
  }).join('')}</div>`;
}

function crestStage() {
  const [center, ...inner] = campuses.map(({ id, name }) => ({ name, url: crestUrls[id] }));
  return `<div class="intro-stage" role="group" aria-label="院校校徽圆阵">
    ${crestRing(outerSchools, 'outer', 42, -75)}
    ${crestRing(inner, 'inner', 23.5)}
    <span class="intro-crest-center">${crestMark(center)}</span>
  </div>`;
}

const practiceModes = [
  ['随机练习', '从一题开始。', '按题号指定一题，也可以直接随机抽题。', ['随机抽题', '提交初答', '接收追问']],
  ['专题训练', '沿着章节练。', '选科目、章、语言和题型，集中补齐薄弱处。', ['宏观经济学', '总需求', '经典模型']],
  ['模拟面试', '先适应现场的节奏。', '限时思考与语音作答。Studio 的语音转写需本机模型。', ['思考 30 秒', '语音作答', '限时重答']]
];

export function introPage() {
  return `<header class="intro-nav"><a href="#/intro" aria-label="经纬·问鼎介绍">经纬·问鼎</a>
    <button type="button" data-intro-exit="home">直接进入</button></header>
  <main id="main" class="intro-main" tabindex="-1">
    <div class="intro-runway">
    <section class="intro-hero" aria-labelledby="intro-title">
      <div class="intro-copy">
        <p>经纬·问鼎 · 经管保研面试陪练</p>
        <h1 id="intro-title" tabindex="-1"><span>从容入场，</span><span>开口有度。</span></h1>
        <p class="intro-deck"><span>在走进面试室之前，</span><wbr><span>把专业知识练成自己的表达。</span></p>
      </div>
      ${crestStage()}
      <div class="intro-hero-actions">
        <button class="intro-cta" type="button" data-intro-exit="practice">开始练一题 <span aria-hidden="true">→</span></button>
        <button class="intro-discover" type="button" data-intro-scroll>看看怎么练 <span aria-hidden="true">↓</span></button>
      </div>
    </section>
    </div>

    <section id="intro-schools" class="intro-modes intro-schools" aria-labelledby="intro-schools-title">
      <div data-intro-reveal><p class="intro-eyebrow">目标院校与项目</p>
        <h2 id="intro-schools-title" tabindex="-1"><span>你的目标，</span><span>由你选择。</span></h2>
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
            <div class="intro-school-caption"><span class="intro-programs-count">${campus.programs.length} 个目标项目</span><h3>${h(campus.name)}</h3><ul class="intro-programs">${campus.programs.map(program => `<li>${h(program)}</li>`).join('')}</ul></div>
          </article>`;
        }).join('')}
      </div>
    </section>

    <section id="intro-method" class="intro-feature intro-method" aria-labelledby="intro-method-title">
      <div class="intro-feature-copy" data-intro-reveal>
        <p class="intro-eyebrow">问答设计</p>
        <h2 id="intro-method-title"><span>追问一层，</span><span>讲透一题。</span></h2>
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
        <h2 id="intro-modes-title"><span>按今天的</span><span>需要练。</span></h2>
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
      <div data-intro-reveal><p class="intro-eyebrow">专硕与学硕</p><h2 id="intro-tracks-title"><span>同一道题，</span><span>两种答法。</span></h2>
        <p>以贷款贴息为例，专硕和学硕会沿着不同的思路追问。</p></div>
      <div class="intro-duo">
        <article class="intro-dialogue" data-intro-reveal><h3>专硕 · 决策与约束</h3><p>如果你是财务负责人，依据什么决定该不该扩产？</p></article>
        <article class="intro-dialogue" data-intro-reveal><h3>学硕 · 机制与检验</h3><p>怎样区分贴息的投资效应和同期订单变化带来的影响？</p></article>
      </div>
    </section>

    <section class="intro-feature intro-progress" aria-labelledby="intro-progress-title">
      <div class="intro-feature-copy" data-intro-reveal><p class="intro-eyebrow">练习进度</p>
        <h2 id="intro-progress-title"><span>每练一题，</span><span>都看得见积累。</span></h2>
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
      <div data-intro-reveal><p class="intro-eyebrow">复盘与重练</p><h2 id="intro-recap-title"><span>练完知道</span><span>下一步。</span></h2>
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

function bindIntroParallax(root) {
  const runway = root.querySelector('.intro-runway');
  const hero = root.querySelector('.intro-hero');
  let frame = 0;
  let current = -1;
  let last = 0;
  runway.classList.add('intro-parallax');
  const measure = () => {
    const travel = Math.max(1, runway.offsetHeight - hero.offsetHeight);
    return Math.min(1, Math.max(0, -runway.getBoundingClientRect().top / travel));
  };
  const draw = now => {
    frame = 0;
    const target = measure();
    const dt = last ? Math.min(48, Math.max(8, now - last)) : 16;
    last = now;
    if (current < 0) current = target;
    else current += (target - current) * (1 - Math.exp(-dt / 95));
    if (Math.abs(target - current) < 0.0008) current = target;
    hero.style.setProperty('--intro-scroll', current.toFixed(4));
    if (current !== target) frame = requestAnimationFrame(draw);
    else last = 0;
  };
  const queue = () => { if (!frame) frame = requestAnimationFrame(draw); };
  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', queue);
  draw(performance.now());
  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener('scroll', queue);
    window.removeEventListener('resize', queue);
  };
}

export function animateIntro(root) {
  bindPreviews(root);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const stopParallax = bindIntroParallax(root);
  if (!('IntersectionObserver' in window)) return stopParallax;
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) {
      entry.target.classList.add('intro-visible');
      observer.unobserve(entry.target);
    }
  }, { threshold: .12 });
  root.querySelector('.intro-main').classList.add('intro-animated');
  root.querySelectorAll('[data-intro-reveal]').forEach(element => observer.observe(element));
  return () => { observer.disconnect(); stopParallax(); };
}
