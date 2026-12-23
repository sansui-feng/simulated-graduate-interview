import {test} from 'node:test';import assert from 'node:assert/strict';import {progress} from '../02_网页源码/00_页面/progress-panel.js';
const rec=(id,iso,g=null)=>({id,sessionId:g||id,groupId:g,stage:'complete',completedAt:Date.parse(iso)});
test('clock uses the configured week, not hardware time zone',()=>{
 const monday='2026-12-20T16:30:00Z',r=rec('q',monday);const now=Date.parse('2026-12-21T06:00Z');
 assert.equal(progress([r],{schedule:{zone:'Asia/Shanghai'}},[],now).weekSessions,1);
 assert.equal(progress([r],{schedule:{zone:'Europe/London'}},[],now).weekSessions,0);
});
test('finishing after midnight Monday counts one group in the finishing week',()=>{
 const a=rec('a','2026-12-20T15:59Z','g'), b=rec('b','2026-12-20T16:01Z','g');
 const g={id:'g',completed:[a,b],size:2},opts={schedule:{zone:'Asia/Shanghai'}},now=b.completedAt+100;
 assert.equal(progress([a,b],opts,[g],now).week.length,1);
 assert.equal(progress([a,b],opts,[g,g],now).weekSessions,1);
 assert.equal(progress([a],opts,[{id:'g',completed:[a],size:2}],a.completedAt).weekSessions,0);
});
