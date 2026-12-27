import test from 'node:test';
import assert from 'node:assert/strict';
import { detailsForB,renderDiagnosis } from '../02_网页源码/00_页面/review-feedback.js';
test('typed B feedback shows distinct sections, original quotes, and escaped data',()=>{
  const body=detailsForB({feedback:'旧合并反馈',evidenceByPhase:{revision:{coach:{correct_parts:['已有内容'],newly_added:['已有内容','这次补充'],still_missing:[{type:'reasoning',point:'<机制>',quote:'学生原话'}],explanation:'解释'}}}});
  assert.match(body,/已经讲清/);assert.match(body,/这次补上的地方/);assert.match(body,/推理环节/);assert.match(body,/&lt;机制&gt;/);assert.match(body,/学生原话/);assert.match(body,/简短解释/);
  assert.equal(body.match(/已有内容/g).length,1);assert.doesNotMatch(body,/旧合并反馈|\[object Object\]/);
});
test('legacy feedback and string gaps remain legible',()=>{
  assert.match(detailsForB({feedback:'旧反馈'}),/旧反馈/);
  const h=detailsForB({feedback:'旧反馈',evidenceByPhase:{revision:{coach:{still_missing:['旧缺口']}}}});
  assert.match(h,/旧反馈/);assert.match(h,/旧缺口/);
  assert.match(renderDiagnosis({issue_type:'reasoning_gap',reason:'缺了机制',issue_quote:'<原话>'}),/推理跳步[\s\S]+缺了机制[\s\S]+&lt;原话&gt;/);
});
