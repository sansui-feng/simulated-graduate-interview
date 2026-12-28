import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {setup, label, alternate, remember, preferred, review, swapButton} from '../02_网页源码/00_页面/interview-track.js';
import {chapterForQuestion} from '../02_网页源码/03_服务适配/topic-catalog.js';
import {isPublishedQuestion} from '../02_网页源码/03_服务适配/question-source.js';
import {httpService} from '../02_网页源码/03_服务适配/http-practice-service.js';

const bank=JSON.parse(readFileSync(new URL('../../a_questions/题库_v1.0.json',import.meta.url),'utf8'));
function store(){
  const state=new Map();
  globalThis.localStorage={getItem:k=>state.get(k)??null,setItem:(k,v)=>state.set(k,v)};
}
test('published A bank, chapter index and picker cover the same 300 (reference content is not in the picker)',()=>{
  store();
  assert.equal(bank.length,300);
  assert.equal(new Set(bank.map(q=>q.question_id)).size,300);
  assert.ok(bank.every(q=>isPublishedQuestion(q)&&chapterForQuestion(q)));
  const s=setup('random',bank);
  assert.equal((s.match(/<option value="Q\d{3}"/g)||[]).length,300);
  for(const id of ['Q001','Q098','Q300'])assert.ok(s.includes('value="'+id+'"'));
  assert.equal((s.match(/name="interview_track"/g)||[]).length,2);
  assert.ok(!s.includes('reference_answer'));
  assert.ok(!setup('topic',bank).includes('name="demo_question"'));
});
test('preferences do not attribute past sessions; unsafe source URL and private absolute path are not displayed',()=>{
  store(); remember('academic');
  assert.equal(preferred(),'academic'); assert.equal(label(null),'旧版未选择方向');
  assert.equal(alternate('academic'),'professional'); assert.equal(swapButton(null),'');
  const v={reference_answer:['<未经转义>'],sources:[{title:'来源',url:'javascript:alert(0)',path:'/private/home/notes.txt',locator:'第 1 页'}],source_gaps:['没有直接数据']};
  assert.equal(review({stage:'awaiting_revision',interviewTrack:'academic',trackReview:v}),'');
  assert.equal(review({stage:'complete',interviewTrack:null,trackReview:v}),'');
  const html=review({stage:'complete',interviewTrack:'academic',trackReview:v});
  for(const s of ['&lt;未经转义&gt;','没有直接数据','notes.txt'])assert.ok(html.includes(s));
  for(const s of ['<未经转义>','javascript:','/private/'])assert.ok(!html.includes(s));
});
test('HTTP creates the selected track and QID; restored drafts and completed review use record identity, not preferences',async()=>{
  store(); const calls=[]; const q=bank.find(q=>q.question_id==='Q098');
  const r={id:'one',session_id:'one',question:q,stage:'awaiting_initial',practice_mode:'random',interview_track:'professional',track_review:{reference_answer:['protected']}};
  const old={...r,id:'legacy',interview_track:null,config:{interview_track:'academic'}};
  let coach={mode:'demo'};
  const original=globalThis.fetch;
  globalThis.fetch=async(path,opts)=>{
    const body=opts.body&&JSON.parse(opts.body);calls.push([path,body]);
    if(path==='/x/sessions/one/state') return {ok:true,json:async()=>({records:[r],sessions:[]})};
    const obj=path==='/x/catalog'?{subjects:[],questions:bank,coach,model_revision:'local-test-v1'}:path==='/x/state'?{records:[r,old],sessions:[]}:r;
    return {ok:true,json:async()=>obj};
  };
  try{
    const first=httpService();await first.bootstrap();
    const a=await first.create({mode:'random',questionId:'Q098',interview_track:'professional'});
    const payload=calls.find(([path])=>path==='/x/sessions')[1];
    assert.equal(payload.interview_track,'professional');assert.equal(payload.questionId,'Q098');
    assert.equal(calls.filter(([path])=>path==='/x/state').length,1);
    assert.ok(calls.some(([path])=>path==='/x/sessions/one/state'));
    assert.equal(a.trackReview,null);assert.equal(first.get('legacy').interviewTrack,null);
    first.draft('one','initial','继续这道题'); remember('academic');
    const restored=httpService();await restored.bootstrap();
    assert.equal(restored.get('one').drafts.initial,'继续这道题');assert.equal(restored.get('one').interviewTrack,'professional');
    r.stage='complete';
    r.provider_provenance={initial:{mode:'demo'},revision:{mode:'compatible',model:'synthetic-test-fixture'}};
    r.evidence={initial:{sources:[{snippet:'追问资料',citation:{title:'前段'}}],coach:{diagnosis:{reason:'检查推理'}}},
      revision:{sources:[{snippet:'反馈资料',grounded_quote:'原句',citation:{title:'后段'}}],coach:{improvement_task:{title:'下一题'}}}};
    const done=httpService();await done.bootstrap();
    coach={mode:'compatible',model:'changed-service'};
    await done.refreshCoach();
    assert.equal(done.coachProvider().model,'changed-service');
    assert.equal(done.get('one').providerProvenance.initial.mode,'demo');
    assert.equal(done.get('one').providerProvenance.revision.model,'synthetic-test-fixture');
    assert.deepEqual(done.evidence('one').map(v=>v.phase),['initial','revision']);
    assert.equal(done.evidence('one')[1].groundedQuote,'原句');
    assert.equal(done.get('one').evidenceByPhase.revision.coach.improvement_task.title,'下一题');
    assert.deepEqual(done.get('one').trackReview.reference_answer,['protected']);
    assert.equal(done.get('legacy').interviewTrack,null);
  }finally{globalThis.fetch=original;}
});

test('an older mock recording cannot auto-submit after a model revision change',async()=>{
  store();let rev='A';let posts=0;
  const r={id:'one',session_id:'s',stage:'awaiting_initial',question:bank[0],practice_mode:'mock'};
  const original=globalThis.fetch;
  globalThis.fetch=async(path,options)=>{
    if(path.startsWith('/api/practice/'))posts++;
    return {ok:true,json:async()=>path==='/x/catalog'?{model_revision:rev,subjects:[],questions:bank,coach:{mode:'compatible'}}:
      (path==='/x/state'||path==='/x/sessions/s/state')?{records:[r],sessions:[]}:path.endsWith('/answer')?{deadline:Date.now()+5000}:r};
  };
  try{
    const a=httpService();await a.bootstrap();await a.startAudio('one','initial');
    assert.equal(a.audioMayResume('one','initial'),true);
    rev='B';const reopened=httpService();await reopened.bootstrap();
    assert.equal(reopened.audioMayResume('one','initial'),false);
    await assert.rejects(reopened.submit('one','initial',{input:'voice',text:'示例转写'}),/手动确认/);
    assert.equal(posts,0);reopened.approveAudio('one','initial');
    await reopened.submit('one','initial',{input:'voice',text:'示例转写'});assert.equal(posts,1);
  }finally{globalThis.fetch=original;}
});
