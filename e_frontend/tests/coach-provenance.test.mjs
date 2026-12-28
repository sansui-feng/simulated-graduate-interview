import test from 'node:test';
import assert from 'node:assert/strict';
import {coachLabel, recordCoach, activeCoachNotice} from '../02_网页源码/03_服务适配/coach-label.js';
test('labels are based on persisted stage provenance, not current configuration',()=>{
  const r={providerMode:'mixed',providerProvenance:{initial:{mode:'compatible',model:'fixture'},revision:{mode:'demo'}}};
  assert.match(coachLabel(recordCoach(r,'initial',true)),/fixture/);
  assert.match(coachLabel(recordCoach(r,'revision',true)),/规则演示/);
  assert.match(coachLabel(recordCoach({providerMode:'compatible'},'initial',true)),/未标明/);
  assert.match(coachLabel(recordCoach({},'initial',false)),/规则演示/);
});
test('mode notice explains remote submission and local speech handling',()=>{
  assert.match(activeCoachNotice({mode:'compatible',model:'test',destination:'http://localhost:1234'}),/test · http:\/\/localhost:1234 模型 API/);
  assert.match(activeCoachNotice({mode:'compatible'}),/不发送原始音频/);
  assert.match(activeCoachNotice({mode:'demo'}),/不调用真实 AI 模型/);
});
