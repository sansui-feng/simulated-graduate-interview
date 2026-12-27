import { migrateTarget } from './target-programs.js';
import { preferred } from '../00_页面/interview-track.js';
/* Single-device experimental adapter. Only unsent drafts/preferences stay in this browser. */
import {bindHttpPlanner} from './http-study-plan.js';
import { phaseOf } from './practice-record.js';
const sleep = ms=>new Promise(r=>setTimeout(r,ms));
const id = ()=>crypto.randomUUID().replaceAll('-','');
const local = (key,def)=>{try{return JSON.parse(localStorage.getItem('de-http-v1:'+key))??def}catch{return def}};
const save=(key,x)=>{localStorage.setItem('de-http-v1:'+key,JSON.stringify(x));return x};
async function request(path,body,headers={}) {
  const raw=body instanceof Blob;
  const resp=await fetch(path,{method:body===undefined?'GET':'POST',cache:'no-store',headers:body===undefined?{}:raw?headers:{'Content-Type':'application/json',...headers},body:body===undefined?undefined:raw?body:JSON.stringify(body)});
  let data;try{data=await resp.json()}catch{throw new Error('本地后端未返回 JSON。请从实验启动器打开网页。')}
  if(!resp.ok)throw Object.assign(new Error(data.error?.message??'HTTP '+resp.status),{code:data.error?.code,status:resp.status});
  return data;
}
export function httpService(){
  let questions=[],subjects=[],records=new Map(),groups=new Map(),asr=false,asrMessage='',coach={mode:"unknown"};
  const classes=new Map();
  const pref=()=>migrateTarget({...{target:'中山大学',theme:'auto',weekly:3,rhythm:''},...local('settings',{})});
  function mapRecord(x){
    const clips=x.recordings??{}, phaseAnswers={},drafts=local('draft:'+x.id,{});
    for(const [p,txt] of [['initial',x.initial_answer],['revision',x.revised_answer]])if(txt!=null){
      const clip=clips[p];phaseAnswers[p]={text:txt,input:clip?.status==='ready'?'voice':'text',duration:clip?.duration??0};
      if(p in drafts){delete drafts[p];save('draft:'+x.id,drafts)}
    }
    const ev=x.evidence?.revision??x.evidence?.initial;
    const evSources=['initial','revision'].flatMap(phase=>(x.evidence?.[phase]?.sources??[]).map(s=>({phase,title:s.citation?.title??'来源',summary:s.snippet,groundedQuote:s.grounded_quote,supports:s.supports,ocr:s.citation?.pdf_verified===false,locator:[s.citation?.locator||'待定位',s.citation?.published_date,s.citation?.period,s.citation?.units,s.citation?.book_pages?.length?'书页 '+[...new Set(s.citation.book_pages)].join('–'):''].filter(Boolean).join(' · '),urls:[...new Set([...(s.citation?.urls??[]),s.citation?.url].filter(Boolean))],reviewStatus:s.citation?.review_status})));
    const cfg=x.config??{},tim=x.deadlines??{},stage=x.abandoned?'abandoned':x.stage;
    const out={id:x.id,question:x.question,mode:x.practice_mode??'random',providerMode:x.provider_mode??x.mode,providerProvenance:x.provider_provenance??{},groupId:cfg.questionCount>1?x.session_id:null,sessionId:x.session_id,
      interviewTrack:Object.hasOwn(x,'interview_track')?x.interview_track:(cfg.interview_track??null),trackReview:stage==='complete'?(x.track_review??null):null,
      stage,failureMessage:x.generation_error?.message,retryable:x.retryable,followup:x.followup,feedback:x.feedback,gap:x.gap,answers:phaseAnswers,drafts,locked:clips,clips,evidence:evSources,evidenceState:ev,evidenceByPhase:x.evidence??{},
      createdAt:x.created_at,completedAt:x.completed_at,initialSeconds:cfg.initialSeconds,revisionSeconds:cfg.revisionSeconds,position:x.position,
      interview:x.practice_mode==='mock'?{thinkingSeconds:{initial:cfg.initialThinking,revision:cfg.revisionThinking},thinkingDeadline:{initial:tim.initial_think,revision:tim.revision_think},answerDeadline:{initial:tim.initial_answer,revision:tim.revision_answer}}:null};
    records.set(out.id,out);return out;
  }
  async function refresh(){const snapshot=await request('/x/state');records=new Map();snapshot.records.forEach(mapRecord);groups=new Map(snapshot.sessions.filter(g=>g.size>1).map(g=>[g.id,g]));}
  const group=g=>{if(!g)return null;const rs=[...records.values()].filter(r=>r.groupId===g.id).sort((a,b)=>a.position-b.position);return {id:g.id,summary:g.summary,size:g.size,mode:g.options.practice_mode,createdAt:g.created,endedAt:g.ended,records:rs,completed:rs.filter(r=>r.stage==='complete')}};
  const matches=(q,f)=>['type','topic','language'].every(k=>!f[k]||q[k]===f[k])&&(!f.chapterId||classes.get(q.question_id)?.c.id===f.chapterId)&&(!f.subjectId||classes.get(q.question_id)?.s.id===f.subjectId);
  const item=async pid=>mapRecord(await request('/x/items/'+pid));
  const settle=async pid=>{
    for(let i=0;i<520;i++){const r=await item(pid);if(!r.stage.endsWith('_running')){await refresh();return records.get(pid)}await sleep(500)}
    throw new Error('后端仍在处理；刷新后可按原练习编号继续。');
  };
  function updateAsr(catalog) {
    asr = catalog.asr_configured === true;
    asrMessage = asr ? '' : catalog.asr_message || '本机尚未配置语音转写。';
  }
  const api={
    async refreshCoach(){const cat=await request('/x/catalog');updateAsr(cat);coach=cat.coach??{mode:"unknown"};return coach},
    async bootstrap(){const cat=await request('/x/catalog');subjects=cat.subjects;questions=cat.questions;updateAsr(cat);coach=cat.coach??{mode:"unknown"};
      for(const s of subjects)for(const c of s.chapters)for(const q of c.questionIds)classes.set(q,{s,c});await refresh()},
    get:id=>records.get(id),list:()=>[...records.values()].sort((a,b)=>b.createdAt-a.createdAt),getGroup:id=>group(groups.get(id)),listGroups:()=>[...groups.values()].map(group),
    getSettings:pref,saveSettings:x=>save('settings',{...pref(),...x}),getReview:()=>local('review',[]),toggleReview(q){let a=api.getReview();return save('review',a.includes(q)?a.filter(i=>i!==q):[...a,q])},
    getMastered:()=>local('mastered',[]),toggleMastered(q){let a=api.getMastered();return save('mastered',a.includes(q)?a.filter(i=>i!==q):[...a,q])},
    classify:id=>{const c=classes.get(id);return c?{subjectId:c.s.id,chapterId:c.c.id}:null},
    getCatalog:()=>subjects,getChapter:id=>classes.get(id)?.c,getQuestion:id=>questions.find(q=>q.question_id===id),listQuestions:()=>questions.slice(),
    countQuestions:(f={})=>questions.filter(q=>matches(q,f)).length,
    getQuestionFilters:(f={})=>({types:[...new Set(questions.map(q=>q.type))],topics:[...new Set(questions.filter(q=>!f.chapterId||classes.get(q.question_id)?.c.id===f.chapterId).map(q=>q.topic))]}),
    async create({mode,failOnce,...options}={}){const req={...options,interview_track:options.interview_track??preferred(),practice_mode:mode??'random'};const mastered=api.getMastered();if(mastered.length&&!req.questionId&&!req.excludeIds)req.excludeIds=mastered;const sig=JSON.stringify(req);const saved=local('pendingCreate',{});const key=saved.sig===sig?saved.key:id();save('pendingCreate',{sig,key});try{const x=await request('/x/sessions',{...req,client_request_id:key});await refresh();save('pendingCreate',{});return records.get(x.id)}catch(e){if(e.status&&e.status<500)save('pendingCreate',{});if(e.code==='empty_or_short_pool'&&mastered.length&&!req.questionId)e.message+=' 已标记为“掌握”的题不会被抽到，可在“成长 → 题库进度”里取消掌握。';throw e}},
    async nextInGroup(sid){const x=await request('/x/sessions/'+sid+'/next',{});await refresh();return records.get(x.id)},
    async endGroup(sid){await request('/x/sessions/'+sid+'/end',{});await refresh()},
    async abandon(pid){return api.endGroup(records.get(pid).sessionId)},
    draft(pid,p,text){const r=records.get(pid);r.drafts[p]=text;save('draft:'+pid,r.drafts);return r},
    async submit(pid,p,answer){await request('/api/practice/'+pid+'/'+p,{answer:answer.text});return settle(pid)},
    async retry(pid){const r=records.get(pid);if(!r.retryable)throw new Error('当前不可重试');await request('/api/practice/'+pid+'/'+phaseOf(r),{retry:true});return settle(pid)},
    resume:settle,evidence:pid=>records.get(pid)?.evidence??[],scores:()=>[],asrAvailable:()=>asr,asrMessage:()=>asrMessage,coachProvider:()=>coach,
    async startThinking(pid,p){await request('/x/items/'+pid+'/'+p+'/think',{});return item(pid)},
    async startAudio(pid,p){const x=await request('/x/items/'+pid+'/'+p+'/answer',{});await item(pid);return x.deadline},
    lock(){}, // Server locks the first successfully uploaded recording.
    async transcribe({blob,pid,phase,token,retry=false}){
      const path='/x/items/'+pid+'/'+phase;
      if(blob){await request(path+'/recording',blob,{'Content-Type':blob.type||'audio/webm','X-Recording-ID':token})}
      let r=await item(pid);
      if(retry&&r.clips[phase]?.status==='failed')await request(path+'/retry-asr',{});
      for(let i=0;i<800;i++){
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
  };Object.assign(api,bindHttpPlanner({api,local,save,request,refresh}));return api;
}
