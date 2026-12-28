import { drawPool, localMastery } from './question-progress.js';
import { filteredGroups } from './http-filtered-groups.js';
import { migrateTarget } from './target-programs.js';
import { preferred } from '../00_页面/interview-track.js';
/* Single-device experimental adapter. Only unsent drafts/preferences stay in this browser. */
import {bindHttpPlanner} from './http-study-plan.js';
import { tabDrafts } from './tab-drafts.js';
import { phaseOf } from './practice-record.js';
const sleep = ms=>new Promise(r=>setTimeout(r,ms));
const id = ()=>crypto.randomUUID().replaceAll('-','');
const local = (key,def)=>{try{return JSON.parse(localStorage.getItem('de-http-v1:'+key))??def}catch{return def}};
const save=(key,x)=>{localStorage.setItem('de-http-v1:'+key,JSON.stringify(x));return x};
async function fetchJSON(path,body,headers={}) {
  const raw=body instanceof Blob;
  const resp=await fetch(path,{method:body===undefined?'GET':'POST',cache:'no-store',headers:body===undefined||raw?headers:{'Content-Type':'application/json',...headers},body:body===undefined?undefined:raw?body:JSON.stringify(body)});
  let data;try{data=await resp.json()}catch{throw new Error('本地后端未返回 JSON。请从实验启动器打开网页。')}
  if(!resp.ok)throw Object.assign(new Error(data.error?.message??'HTTP '+resp.status),{code:data.error?.code,status:resp.status});
  return data;
}
export function httpService(){
  let questions=[],subjects=[],records=new Map(),groups=new Map(),asr=false,asrMessage='',coach={mode:"unknown"};
  const classes=new Map();
  let revision='',profile='',epoch=0,loading=false;
  const scope = () => 'studio:' + coach.mode + ':' + profile;
  const drafts = tabDrafts(scope,pid=>local('draft:'+pid,{}),(pid,value)=>save('draft:'+pid,value));
  const changed=()=>Object.assign(new Error('模型设置已改变，当前操作已停止。请重新确认配置；不会自动提交或重发。'),{code:'model_config_changed'});
  async function request(path,body,headers={}) {
    if(loading)throw changed();
    const start=epoch;
    try {
      const data=await fetchJSON(path,body,{...headers,'X-Model-Revision':revision});
      if(start!==epoch)throw changed();
      return data;
    } catch(error) {
      if(error.code==='model_config_changed' && start===epoch)
        globalThis.dispatchEvent?.(new Event('jw-model-changed'));
      throw error;
    }
  }
  function installState(snapshot){
    records=new Map();snapshot.records.forEach(mapRecord);
    groups=new Map(snapshot.sessions.filter(g=>g.size>1).map(g=>[g.id,g]));
  }
  async function loadProfile(){
    // Install the catalogue, practice history and statistics as a single revision.
    // Never expose history from the old DB with the new coach badge.
    const start=++epoch;loading=true;
    records=new Map();groups=new Map();classes.clear();questions=[];subjects=[];
    revision='';coach={mode:'unknown'};asr=false;
    try {
      const cat=await fetchJSON('/x/catalog');
      const rev=cat.model_revision;
      if(!rev)throw new Error('启动器版本不匹配。请更新本机服务后重试。');
      const snapshot=await fetchJSON('/x/state',undefined,{'X-Model-Revision':rev});
      if(start!==epoch)throw changed();
      revision=rev;profile=cat.profile_id;subjects=cat.subjects;questions=cat.questions;
      coach={...cat.coach,destination:cat.model_destination||''};updateAsr(cat);
      for(const s of subjects)for(const c of s.chapters)for(const q of c.questionIds)classes.set(q,{s,c});
      installState(snapshot);
      // Preserve old browser-composed groups only when they actually belong to this database.
      // New sessions are always server-native, so moving browsers never shortens a group.
      const legacy=local('filtered-groups:studio:'+coach.mode,{});
      const owned=Object.fromEntries(Object.entries(legacy).filter(([,g])=>g.items.some(pid=>records.has(pid))));
      if(Object.keys(owned).length)save('filtered-groups:'+scope(),{...owned,...local('filtered-groups:'+scope(),{})});
      return coach;
    } finally {if(start===epoch)loading=false;}
  }
  const pref=()=>migrateTarget({...{target:'中山大学',theme:'auto',weekly:3,rhythm:''},...local('settings',{})});
  function mapRecord(x){
    const clips=x.recordings??{}, phaseAnswers={};
    for(const [p,txt] of [['initial',x.initial_answer],['revision',x.revised_answer]])if(txt!=null){
      const clip=clips[p];phaseAnswers[p]={text:txt,input:clip?.status==='ready'?'voice':'text',duration:clip?.duration??0};
      drafts.submitted(x.id,p,txt);
    }
    const ev=x.evidence?.revision??x.evidence?.initial;
    const evSources=['initial','revision'].flatMap(phase=>(x.evidence?.[phase]?.sources??[]).map(s=>({phase,title:s.citation?.title??'来源',summary:s.snippet,groundedQuote:s.grounded_quote,supports:s.supports,ocr:s.citation?.pdf_verified===false,locator:[s.citation?.locator||'待定位',s.citation?.published_date,s.citation?.period,s.citation?.units,s.citation?.book_pages?.length?'书页 '+[...new Set(s.citation.book_pages)].join('–'):''].filter(Boolean).join(' · '),urls:[...new Set([...(s.citation?.urls??[]),s.citation?.url].filter(Boolean))],reviewStatus:s.citation?.review_status})));
    const cfg=x.config??{},tim=x.deadlines??{},stage=x.abandoned?'abandoned':x.stage;
    const out={id:x.id,question:x.question,mode:x.practice_mode??'random',providerMode:x.provider_mode??x.mode,providerProvenance:x.provider_provenance??{},groupId:cfg.questionCount>1?x.session_id:null,sessionId:x.session_id,
      interviewTrack:Object.hasOwn(x,'interview_track')?x.interview_track:(cfg.interview_track??null),trackReview:stage==='complete'?(x.track_review??null):null,
      stage,failureCode:x.generation_error?.code,failureMessage:x.generation_error?.message,retryable:x.retryable,followup:x.followup,feedback:x.feedback,gap:x.gap,answers:phaseAnswers,drafts:drafts.read(x.id),locked:clips,clips,evidence:evSources,evidenceState:ev,evidenceByPhase:x.evidence??{},
      createdAt:x.created_at,completedAt:x.completed_at,initialSeconds:cfg.initialSeconds,revisionSeconds:cfg.revisionSeconds,position:x.position,
      interview:x.practice_mode==='mock'?{thinkingSeconds:{initial:cfg.initialThinking,revision:cfg.revisionThinking},thinkingDeadline:{initial:tim.initial_think,revision:tim.revision_think},answerDeadline:{initial:tim.initial_answer,revision:tim.revision_answer}}:null};
    records.set(out.id,out);return out;
  }
  async function refresh(){installState(await request('/x/state'));}
  const group=g=>{if(!g)return null;const rs=[...records.values()].filter(r=>r.groupId===g.id).sort((a,b)=>a.position-b.position);return {id:g.id,summary:g.summary,size:g.size,mode:g.options.practice_mode,createdAt:g.created,endedAt:g.ended,records:rs,completed:rs.filter(r=>r.stage==='complete')}};
  const matches=(q,f)=>['type','topic','language'].every(k=>!f[k]||q[k]===f[k])&&(!f.chapterId||classes.get(q.question_id)?.c.id===f.chapterId)&&(!f.subjectId||classes.get(q.question_id)?.s.id===f.subjectId);
  // Home/growth keep the complete snapshot, but a mutation touches only one session (at most five items).
  async function refreshSession(sid){
    if(!sid){await refresh();return}  // An older standalone record has no Studio session.
    const snapshot=await request('/x/sessions/'+sid+'/state');
    snapshot.records.forEach(mapRecord);
    for(const g of snapshot.sessions) if(g.size>1)groups.set(g.id,g);
  }
  const item=async pid=>mapRecord(await request('/x/items/'+pid));
  const settle=async pid=>{
    for(let i=0;i<520;i++){const r=await item(pid);if(!r.stage.endsWith('_running')){await refreshSession(r.sessionId);return records.get(pid)}await sleep(500)}
    throw new Error('后端仍在处理；刷新后可按原练习编号继续。');
  };
  function updateAsr(catalog) {
    asr = catalog.asr_configured === true;
    asrMessage = asr ? '' : catalog.asr_message || '本机尚未配置语音转写。';
  }
  const mastery = localMastery(scope);
  const questionsFor = (filters = {}) => questions.filter(question => matches(question, filters));
  const candidates = (filters = {}) => drawPool(questionsFor(filters), mastery.getMastered(), filters.excludeId);
  const countPool=filters=>candidates(filters).length;
  async function createItem(options, questionId, key) {
    const { mode, failOnce, questionCount, ...filters } = options;
    if(!questionId && mastery.getMastered().size){
      // The actual draw, group length and next item are persisted on the server.
      filters.excludeIds=[...mastery.getMastered()].sort();
      if(countPool(filters)<(questionCount??1))throw new Error('可抽题量不足。请减少本场题数、放宽筛选或取消部分掌握标记。');
      // Preserve drawPool's fallback when the sole eligible question is excludeId.
      if(filters.excludeId && !candidates(filters).some(q=>q.question_id!==filters.excludeId))delete filters.excludeId;
    }
    const body = { ...filters, practice_mode: mode ?? 'random', questionCount: questionId ? 1 : questionCount ?? 1,
      interview_track: filters.interview_track ?? preferred(), client_request_id: key };
    if (questionId) {
      body.questionId = questionId;
      delete body.excludeId;
    }
    const item = await request('/x/sessions', body);
    await refreshSession(item.session_id);
    return records.get(item.id);
  }
  const endSession = async sid => {
    await request('/x/sessions/' + sid + '/end', {});
    await refreshSession(sid);
  };
  const browserGroups = filteredGroups({ local, save, scope, record: pid => records.get(pid), open: createItem, end: endSession });

  async function create(options = {}, fixedKey) {
    options = { ...options, interview_track: options.interview_track ?? preferred() };
    const sig = JSON.stringify(options);
    const pendingKey = 'pendingCreate:' + scope();
    const pending = local(pendingKey, {});
    const key = fixedKey ?? (pending.sig === sig ? pending.key : id());
    if (!fixedKey) save(pendingKey, { sig, key });
    const selectionKey = 'filtered-single:' + scope() + ':' + key;
    try {
      let result;
      const groupId = 'filtered-' + key;
      const selected = local(selectionKey, null);
      if (browserGroups.has(groupId)) {
        result = await browserGroups.create(groupId, options);
      } else if (selected) {
        result = await createItem(options, selected, key);
      } else {
        result = await createItem(options, options.questionId, key);
      }
      if (!fixedKey) {
        save(pendingKey, {});
        if (local(selectionKey, null)) localStorage.removeItem('de-http-v1:' + selectionKey);
      }
      return result;
    } catch (error) {
      // An ambiguous response keeps the same request ID and local selection for retry.
      if (!fixedKey && error.status && error.status < 500) {
        save(pendingKey, {});
        if (local(selectionKey, null)) localStorage.removeItem('de-http-v1:' + selectionKey);
      }
      throw error;
    }
  }
  // Pin automatic mock submission to the service the student saw when recording.
  // A reopened tab / restarted launcher must not adopt fresh consent for an older clip.
  const audioKey=(pid,phase)=>'recorded-model:'+pid+':'+phase;
  const audioMayResume=(pid,phase)=>!loading && Boolean(revision) && local(audioKey(pid,phase),null)===revision;
  function approveAudio(pid,phase) {
    if(loading || !revision)throw changed();
    save(audioKey(pid,phase),revision);
  }
  const api={
    refreshCoach:loadProfile, bootstrap:loadProfile, modelRevision:()=>revision,
    pauseForConfig(){++epoch;loading=true;},
    get: id => records.has(id) ? browserGroups.decorate([{...records.get(id),drafts:drafts.read(id)}])[0] : undefined,
    profileScope:scope,
    list: () => browserGroups.decorate([...records.values()]).sort((a,b)=>b.createdAt-a.createdAt),
    getGroup: id => browserGroups.has(id) ? browserGroups.listGroups().find(item => item.id === id) : group(groups.get(id)),
    listGroups: () => [...[...groups.values()].map(group), ...browserGroups.listGroups()].sort((a, b) => b.createdAt - a.createdAt),
    getSettings:pref,saveSettings:x=>save('settings',{...pref(),...x}),getReview:()=>local('review:'+scope(),[]),toggleReview(q){let a=api.getReview();return save('review:'+scope(),a.includes(q)?a.filter(i=>i!==q):[...a,q])},
    getCatalog:()=>subjects,getChapter:id=>classes.get(id)?.c,getQuestion:id=>questions.find(q=>q.question_id===id),listQuestions:()=>questions.slice(),
    ...mastery, questionsFor, drawCount: filters => candidates(filters).length,
    countQuestions:(f={})=>questions.filter(q=>matches(q,f)).length,
    getQuestionFilters:(f={})=>({types:[...new Set(questions.map(q=>q.type))],topics:[...new Set(questions.filter(q=>!f.chapterId||classes.get(q.question_id)?.c.id===f.chapterId).map(q=>q.topic))]}),
    create,
    async nextInGroup(sid){
      if (browserGroups.has(sid)) return browserGroups.next(sid);
      const x=await request('/x/sessions/'+sid+'/next',{});await refreshSession(sid);return records.get(x.id);
    },
    endGroup: sid => browserGroups.has(sid) ? browserGroups.end(sid) : endSession(sid),
    async abandon(pid){return api.endGroup(records.get(pid).sessionId)},
    draft(pid,p,text){const r=records.get(pid);if(!r||r.stage!=='awaiting_'+p)throw new Error('该阶段已变化，草稿未保存。');r.drafts=drafts.write(pid,p,text);return r},
    audioMayResume,approveAudio,
    async submit(pid,p,answer){
      if(records.get(pid)?.mode==='mock' && answer.input==='voice' && !audioMayResume(pid,p))
        throw new Error('录音对应的模型设置已变更。请核对当前服务，手动确认后再提交。');
      await request('/api/practice/'+pid+'/'+p,{answer:answer.text});return settle(pid)},
    async retry(pid){const r=records.get(pid);if(!r.retryable)throw new Error('当前不可重试');await request('/api/practice/'+pid+'/'+phaseOf(r),{retry:true});return settle(pid)},
    resume:settle,evidence:pid=>records.get(pid)?.evidence??[],scores:()=>[],asrAvailable:()=>asr,asrMessage:()=>asrMessage,coachProvider:()=>coach,
    async startThinking(pid,p){await request('/x/items/'+pid+'/'+p+'/think',{});return item(pid)},
    async startAudio(pid,p){const x=await request('/x/items/'+pid+'/'+p+'/answer',{});await item(pid);approveAudio(pid,p);return x.deadline},
    lock(){}, // Server locks the first successfully uploaded recording.
    async transcribe({blob,pid,phase,token,retry=false}){
      const start=epoch;
      const path='/x/items/'+pid+'/'+phase;
      if(blob){await request(path+'/recording',blob,{'Content-Type':blob.type||'audio/webm','X-Recording-ID':token})}
      let r=await item(pid);
      if(retry&&r.clips[phase]?.status==='failed')await request(path+'/retry-asr',{});
      for(let i=0;i<800;i++){
        if(start!==epoch)throw changed();
        r=await item(pid);const clip=r.clips[phase];
        if(clip?.status==='ready')return {text:clip.transcript,demo:false,duration:clip.duration};
        if(['failed','expired'].includes(clip?.status)){
          const labels={asr_unavailable:'本机缺少离线转写引擎或模型',no_speech:'未识别到清晰语音',invalid_audio:'录音无法解码',audio_duration:'录音长度不符合时限',recording_expired:'原录音已过期',asr_interrupted:'转写进程中断'};
          throw new Error((labels[clip.error]??'转写未成功')+'；未生成任何替代文字。')
        }
        await sleep(500)
      }
      throw new Error('转写仍在执行，请稍后从同一练习恢复。');
    }
  };Object.assign(api,bindHttpPlanner({api,local:(k,d)=>local(scope()+':'+k,d),save:(k,v)=>save(scope()+':'+k,v),refresh}));return api;
}
