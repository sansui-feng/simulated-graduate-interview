/* Strict whitelist finance-video card. Catalog metadata only; video loads on explicit click. */
import { h } from './page-elements.js';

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
export function learningPlaceholder(){
  return '<aside class="learning-card jump-target" id="learning-extension" tabindex="-1" data-learning-slot hidden aria-label="白名单财经视频拓展"></aside>';
}
export function learningMarkup(question,result){
  const status=result?.status||'loading';
  const item=status==='recommended'?result.material:null;
  const link=item&&officialURL(item),embed=link&&playerURL(item);
  if(!link)return '';
  let body='';
  {
    const type='本题相关财经视频';
    const author=typeof item.author==='string'&&item.author.trim()? ' · '+h(item.author):'';
    body='<div class="learning-item"><p class="learning-label"><span>'+h(type)+'</span> '+h(formats[item.platform].label)+author+'</p>'+
      '<h4>'+h(item.title)+'</h4><p class="small muted">'+'视频位置：'+h(item.locator)+'</p>'+
      (item.note?'<p class="learning-scope"><strong>与本题的关联：</strong>'+h(item.note)+'</p>':'')+
      (item.scope?'<p class="small muted">'+h(item.scope)+'</p>':'')+
      '<div class="learning-actions">'+(embed?'<button type="button" class="button secondary" data-learning-action="play">页内观看</button>':'')+
      '<a class="quiet-link" href="'+h(link)+'" target="_blank" rel="noopener noreferrer">'+'在原站观看 ↗'+'</a></div>'+
      '<div data-learning-player hidden></div>'+
      (embed?'<p class="small muted">由哔哩哔哩官方播放器提供；若被限制或无法播放，请在原站观看。</p>':'')+
      '</div>';
  }
  return '<div class="learning-head"><div><p class="overline">知识拓展 · 财经白名单</p><h3>财经视频拓展</h3></div><span class="learning-caption">非标准答案</span></div>'+
    '<p class="small muted">仅推荐 C 岗已确认的白名单账号视频。建议先独立作答；案例与观点不等于标准答案、实时政策或实证依据。</p>'+body;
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
    const el=root.querySelector('[data-learning-slot]');
    if(!el)return;
    const markup=learningMarkup(state.question,state.result);
    const changed=el.hidden!==!markup;
    el.hidden=!markup;
    el.innerHTML=markup;
    const nav=root.querySelector('[data-section-jump="learning-extension"]');
    if(nav)nav.hidden=!markup;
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
  function mount(record){
    const slot=root.querySelector('[data-learning-slot]');
    if(!record||!slot||!record.id){abort();return}
    const key=record.id+':'+record.question.question_id;
    if(active?.key===key){paint(active);return}
    abort();
    const state={key,id:record.id,question:record.question,result:{status:online?'loading':'offline',material:null}};
    active=state;paint(state);
    // Let the question, controls and draft render first. Independent request never gates answering.
    if(online)state.defer=setTimeout(()=>void load(state),0);
  }
  function click(event){
    const b=event.target.closest?.('[data-learning-action]');
    if(!b||!active||!isVisible(active.id))return;
    const slot=root.querySelector('[data-learning-slot]'),host=slot?.querySelector('[data-learning-player]');
    if(!host)return;
    if(b.dataset.learningAction==='close'){
      host.replaceChildren();host.hidden=true;
      const play=slot.querySelector('[data-learning-action="play"]');if(play)play.hidden=false;
      return;
    }
    if(b.dataset.learningAction!=='play')return;
    const url=playerURL(active.result?.material);
    if(!url)return;
    const doc=root.ownerDocument,frame=doc.createElement('iframe');
    frame.src=url;frame.title='哔哩哔哩官方播放器 · '+String(active.result.material.title||'相关视频');
    frame.loading='lazy';frame.referrerPolicy='no-referrer';frame.allowFullscreen=true;
    frame.setAttribute('allow','fullscreen; autoplay \'none\'');
    const close=doc.createElement('button');close.type='button';close.className='text-button';
    close.dataset.learningAction='close';close.textContent='关闭播放器';
    host.replaceChildren(frame,close);host.hidden=false;b.hidden=true;
  }
  root.addEventListener('click',click);
  return {mount,dispose:abort};
}
