/* Strict whitelist finance-video tab. Video loads on explicit click. */
import { h } from './page-elements.js';
import { topicName } from '../03_服务适配/topic-catalog.js';

const formats=Object.freeze({
  bilibili:{label:'哔哩哔哩',hosts:['www.bilibili.com','bilibili.com'],kind:'video'},
  douyin:{label:'抖音',hosts:['www.douyin.com','douyin.com','jingxuan.douyin.com'],kind:'video'}
});
export function officialURL(item){
  const p=formats[item?.platform];
  const level=item?.match_level;
  const verified=level==='topic'&&item?.category==='finance_case'&&item?.verification==='public_finance_metadata'&&typeof item?.author_id==='string'&&item.author_id.length>0;
  if(!p || item.kind!=='video' || item.type!==item.platform || !verified)return '';
  try{
    const u=new URL(item.url);
    const path=item.platform==='bilibili'?/^\/video\/(BV[A-Za-z0-9]{10}|av[0-9]+)\/?$/:/^\/(?:m\/)?video\/[0-9]+\/?$/;
    return u.protocol==='https:' && p.hosts.includes(u.hostname) && path.test(u.pathname) && !u.username && !u.password && (!u.port || u.port==='443') ? u.href : '';
  }catch{return ''}
}
export function playerURL(item){
  const link=officialURL(item),p=item?.playback;
  if(!link||item.platform!=='bilibili'||!p)return '';
  const path=new URL(link).pathname;
  const match=/^\/video\/(BV[A-Za-z0-9]{10}|av[0-9]+)\/?$/.exec(path);
  if(!match || !Number.isInteger(p.part) || p.part<1 || p.part>10000 ||
    !Number.isInteger(p.start_seconds) || p.start_seconds<0 || p.start_seconds>86400)return '';
  const id=match[1],u=new URL('https://player.bilibili.com/player.html');
  if(id.startsWith('BV')&&p.bvid===id)u.searchParams.set('bvid',id);
  else if(id.startsWith('av')&&Number.isInteger(p.aid)&&p.aid===Number(id.slice(2)))u.searchParams.set('aid',String(p.aid));
  else return '';
  u.searchParams.set('p',String(p.part));
  u.searchParams.set('t',String(p.start_seconds));
  u.searchParams.set('autoplay','0');
  u.searchParams.set('danmaku','0');
  return u.href;
}
export function learningLayout(label, body){
  return `<div class="learning-tabs" role="tablist" aria-label="本题视图" data-learning-tabs hidden>
    <button type="button" id="learning-original-tab" role="tab" aria-controls="learning-original" aria-selected="true" data-learning-tab="original">${h(label)}</button>
    <button type="button" id="learning-video-tab" role="tab" aria-controls="learning-video" aria-selected="false" tabindex="-1" data-learning-tab="video">财经视频</button>
  </div>
  <div id="learning-original" data-learning-original>${body}</div>
  <section id="learning-video" class="learning-view" role="tabpanel" aria-labelledby="learning-video-tab" tabindex="0" data-learning-slot hidden></section>`;
}

export function learningMarkup(question,result,returnLabel='返回答题'){
  const item=result?.status==='recommended'?result.material:null;
  const link=officialURL(item),embed=link&&playerURL(item);
  if(!link)return '';
  const platform=formats[item.platform].label;
  const sourceLink=`<a class="quiet-link" href="${h(link)}" target="_blank" rel="noopener noreferrer">在原站观看 ↗</a>`;
  const topic=question?.topic?topicName(question.topic):'';
  return `<header class="learning-title">
    <h2>财经视频拓展</h2>
    <button type="button" class="quiet-link" data-learning-action="return">← ${h(returnLabel)}</button>
  </header>
  <div class="learning-grid">
    <div class="learning-playback">
      <div class="learning-screen">
        <div class="learning-poster" data-learning-poster>
          ${embed?'<button type="button" class="button secondary" data-learning-action="play">加载播放器</button>':sourceLink}
          <p>${embed?'点击后加载哔哩哔哩官方播放器。':'该视频在'+h(platform)+'原站观看。'}</p>
        </div>
        <div data-learning-player hidden></div>
      </div>
      <div class="learning-player-actions">
        ${embed?sourceLink:''}
        <button type="button" class="text-button" data-learning-action="close" hidden>关闭播放器</button>
      </div>
    </div>
    <aside class="learning-information" aria-label="视频信息">
      <p class="small learning-source">${h(platform)}${item.author?' · '+h(item.author):''}</p>
      <h3>${h(item.title)}</h3>
      ${item.locator?`<p class="small muted">视频位置 · ${h(item.locator)}</p>`:''}
      ${item.note?`<section><h4>与本题的关联</h4><p>${h(item.note)}</p></section>`:''}
      ${topic?`<section><h4>拓展知识点</h4><p class="learning-topic">${h(topic)}</p></section>`:''}
      <section class="learning-provenance"><h4>来源说明</h4>
        <p>财经白名单 · ${h(platform)}原发作品${item.metadata_checked_on?' · 元数据核对于 '+h(item.metadata_checked_on):''}</p>
        ${item.scope?`<p>${h(item.scope)}</p>`:''}
      </section>
    </aside>
  </div>`;
}
export function createLearningController(root,{online=false,isVisible=()=>true,fetcher=globalThis.fetch,timeoutMs=6000,onVisibilityChange=()=>{}}={}){
  let active=null;
  function abort(){
    if(!active)return;
    clearTimeout(active.defer);clearTimeout(active.timeout);
    active.controller?.abort();
    active=null;
  }
  function paint(state){
    if(active!==state || !isVisible(state.id))return;
    const pane=root.querySelector('[data-learning-slot]');
    const tabs=root.querySelector('[data-learning-tabs]');
    const original=root.querySelector('[data-learning-original]');
    if(!pane||!tabs||!original)return;
    const label=tabs.querySelector('[data-learning-tab="original"]').textContent.trim();
    const markup=learningMarkup(state.question,state.result,'返回'+label);
    const hasVideo=Boolean(markup);
    const video=hasVideo&&state.tab==='video';
    const changed=pane.hidden!==!video||tabs.hidden!==!hasVideo;
    tabs.hidden=!hasVideo;
    tabs.toggleAttribute('data-video-active',video);
    pane.hidden=!video;
    original.hidden=video;
    if(hasVideo){
      original.setAttribute('role','tabpanel');
      original.setAttribute('aria-labelledby','learning-original-tab');
    }
    if(!video)clearPlayer(pane);
    if(state.pane!==pane||state.markup!==markup){
      pane.innerHTML=markup;
      state.pane=pane;
      state.markup=markup;
    }
    for(const tab of tabs.querySelectorAll('[data-learning-tab]')){
      const selected=(tab.dataset.learningTab==='video')===video;
      tab.setAttribute('aria-selected',String(selected));
      tab.tabIndex=selected?0:-1;
    }
    if(changed)onVisibilityChange();
  }
  async function load(state){
    if(active!==state||!isVisible(state.id))return;
    state.controller=new AbortController();
    state.timeout=setTimeout(()=>state.controller.abort(),timeoutMs);
    try{
      const resp=await fetcher('/x/items/'+encodeURIComponent(state.id)+'/supplement',{signal:state.controller.signal,cache:'no-store',credentials:'same-origin'});
      if(!resp.ok)throw Error('recommendation unavailable');
      const result=await resp.json();
      if(active===state && isVisible(state.id)){state.result=result;paint(state)}
    }catch{
      if(active===state && isVisible(state.id)){state.result={status:'search_incomplete',material:null};paint(state)}
    }finally{clearTimeout(state.timeout)}
  }
  function mount(record,view){
    const slot=root.querySelector('[data-learning-slot]');
    if(!record||!slot||!record.id){abort();return}
    const key=record.id+':'+record.question.question_id;
    if(active?.key===key){
      if(active.view!==view){active.view=view;active.tab='original'}
      paint(active);
      return;
    }
    abort();
    const state={key,view,id:record.id,question:record.question,tab:'original',
      result:{status:online?'loading':'offline',material:null}};
    active=state;paint(state);
    // Let the question, controls and draft render first. Independent request never gates answering.
    if(online)state.defer=setTimeout(()=>void load(state),0);
  }
  function selectTab(tab){
    if(!active||!isVisible(active.id)||root.querySelector('[data-learning-tabs]')?.hidden!==false)return;
    if(active.tab===tab)return;
    const viewport=root.ownerDocument.defaultView;
    if(tab==='video')active.originalScroll=viewport.scrollY;
    active.tab=tab;
    paint(active);
    root.querySelector('[data-learning-tab][aria-selected="true"]')?.focus({preventScroll:true});
    if(tab==='original')viewport.scrollTo({top:active.originalScroll??0,behavior:'instant'});
  }
  function clearPlayer(pane){
    const host=pane.querySelector('[data-learning-player]');
    if(!host||host.hidden)return;
    host.replaceChildren();
    host.hidden=true;
    pane.querySelector('[data-learning-poster]').hidden=false;
    pane.querySelector('[data-learning-action="close"]').hidden=true;
  }
  function click(event){
    const tab=event.target.closest?.('[data-learning-tab]');
    if(tab){selectTab(tab.dataset.learningTab);return}
    const b=event.target.closest?.('[data-learning-action]');
    if(!b||!active||!isVisible(active.id))return;
    if(b.dataset.learningAction==='return'){selectTab('original');return}
    const slot=root.querySelector('[data-learning-slot]'),host=slot?.querySelector('[data-learning-player]');
    if(!host||slot.hidden)return;
    if(b.dataset.learningAction==='close'){
      clearPlayer(slot);
      slot.querySelector('[data-learning-action="play"]')?.focus({preventScroll:true});
      return;
    }
    if(b.dataset.learningAction!=='play')return;
    const url=playerURL(active.result?.material);
    if(!url)return;
    const doc=root.ownerDocument,frame=doc.createElement('iframe');
    frame.src=url;frame.title='哔哩哔哩官方播放器 · '+String(active.result.material.title||'相关视频');
    frame.loading='lazy';frame.referrerPolicy='no-referrer';frame.allowFullscreen=true;
    frame.setAttribute('allow','fullscreen; autoplay \'none\'');
    host.replaceChildren(frame);
    host.hidden=false;
    slot.querySelector('[data-learning-poster]').hidden=true;
    const close=slot.querySelector('[data-learning-action="close"]');
    close.hidden=false;
    close.focus({preventScroll:true});
  }
  root.addEventListener('click',click);
  root.addEventListener('keydown',event=>{
    const tab=event.target.closest?.('[data-learning-tab]');
    if(!tab||!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
    event.preventDefault();
    selectTab(event.key==='Home'?'original':event.key==='End'?'video':
      tab.dataset.learningTab==='original'?'video':'original');
  });
  return {mount,dispose:abort};
}
