import {test} from 'node:test';
import assert from 'node:assert/strict';
import {doneIndex, coverage, typeSummary, bankFilterFromRoute, filterQuestions} from '../02_网页源码/03_服务适配/question-progress.js';
import {httpService} from '../02_网页源码/03_服务适配/http-practice-service.js';

const q=(id,type,language='zh')=>({question_id:id,type,language,topic:'宏观经济学 > 教材 > 第1章 导论 > '+id,stem:'题',material:'',source:'原创'});
const bank=[q('Q001','概念辨析'),q('Q002','概念辨析','en'),q('Q003','经典模型'),q('Q004','数据判断','en')];
const record=(id,qid,stage='complete',completedAt=0)=>({id,stage,completedAt,question:{question_id:qid}});

test('doneIndex counts only complete rounds and keeps attempts and latest finish',()=>{
  const done=doneIndex([
    record('a','Q001','complete',100),record('b','Q001','complete',300),record('c','Q001','awaiting_revision',500),
    record('d','Q002','abandoned',600),record('e','Q002','complete',200)
  ]);
  assert.equal(done.size,2);
  assert.deepEqual(done.get('Q001'),{attempts:2,lastCompletedAt:300});
  assert.deepEqual(done.get('Q002'),{attempts:1,lastCompletedAt:200});
  assert.equal(doneIndex(null).size,0);
});

test('coverage, type summary and bank filters separate done and undone',()=>{
  const done=doneIndex([record('a','Q001','complete',100),record('b','Q003','complete',200)]);
  assert.deepEqual(coverage(bank,done),{total:4,done:2,undone:2});
  assert.deepEqual(coverage(bank,done,item=>item.type==='概念辨析'),{total:2,done:1,undone:1});
  assert.deepEqual(typeSummary(bank,done),[
    {type:'概念辨析',total:2,done:1,undone:1},
    {type:'经典模型',total:1,done:1,undone:0},
    {type:'数据判断',total:1,done:0,undone:1}
  ]);
  const mastered=new Set(['Q002','Q004']);
  assert.deepEqual(filterQuestions(bank,'all',{done,mastered}).map(x=>x.question_id),['Q001','Q002','Q003','Q004']);
  assert.deepEqual(filterQuestions(bank,'done',{done,mastered}).map(x=>x.question_id),['Q001','Q003']);
  assert.deepEqual(filterQuestions(bank,'undone',{done,mastered}).map(x=>x.question_id),['Q002','Q004']);
  assert.deepEqual(filterQuestions(bank,'mastered',{done,mastered}).map(x=>x.question_id),['Q002','Q004']);
  assert.equal(bankFilterFromRoute('bank'),'all');
  assert.equal(bankFilterFromRoute('bank-undone'),'undone');
  assert.equal(bankFilterFromRoute('bank-mastered'),'mastered');
});

test('HTTP service sends mastered ids as excludeIds only for undirected draws',async()=>{
  const state=new Map();
  globalThis.localStorage={getItem:k=>state.get(k)??null,setItem:(k,v)=>state.set(k,v)};
  const calls=[];const item={id:'one',session_id:'one',question:bank[0],stage:'awaiting_initial',practice_mode:'random',interview_track:'professional'};
  globalThis.fetch=async(path,opts)=>{
    const body=opts.body&&JSON.parse(opts.body);calls.push([path,body]);
    if(path==='/x/catalog')return {ok:true,json:async()=>({subjects:[{id:'macro',chapters:[{id:'mankiw-9-ch12',questionIds:['Q001']}]}],questions:bank,coach:{mode:'demo'}})};
    if(path==='/x/state')return {ok:true,json:async()=>({records:[item],sessions:[]})};
    if(path==='/x/sessions'&&body.excludeIds?.includes('Q004'))return {ok:false,status:422,json:async()=>({error:{code:'empty_or_short_pool',message:'符合条件 0 题，不足本场 1 题（演示）'}})};
    return {ok:true,json:async()=>item};
  };
  const s=httpService();await s.bootstrap();
  assert.deepEqual(s.classify('Q001'),{subjectId:'macro',chapterId:'mankiw-9-ch12'});
  assert.deepEqual(s.getMastered(),[]);
  s.toggleMastered('Q001');s.toggleMastered('Q002');
  assert.deepEqual(s.getMastered(),['Q001','Q002']);
  await s.create({mode:'random'});
  const plain=calls.filter(([path])=>path==='/x/sessions').at(-1)[1];
  assert.deepEqual(plain.excludeIds,['Q001','Q002']);
  await s.create({mode:'random',questionId:'Q001'});
  const directed=calls.filter(([path])=>path==='/x/sessions').at(-1)[1];
  assert.equal(directed.questionId,'Q001');
  assert.ok(!('excludeIds' in directed));
  s.toggleMastered('Q002');s.toggleMastered('Q003');s.toggleMastered('Q004');
  assert.deepEqual(s.getMastered(),['Q001','Q003','Q004']);
  await assert.rejects(s.create({mode:'random',questionCount:1,interview_track:'academic'}),/掌握/);
});
