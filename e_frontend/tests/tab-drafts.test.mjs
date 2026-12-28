import assert from 'node:assert/strict';
import test from 'node:test';
import { tabDrafts } from '../02_网页源码/03_服务适配/tab-drafts.js';
function storage(){const m=new Map();return {getItem:k=>m.get(k),setItem:(k,v)=>m.set(k,v)}}
test('tab drafts survive competing writes; submission only consumes matching value',()=>{
 const shared=new Map(),a=storage(),b=storage();
 const create=tab=>tabDrafts(()=> 'profile1',pid=>structuredClone(shared.get(pid)||{}),(pid,v)=>shared.set(pid,structuredClone(v)),tab);
 const A=create(a),B=create(b);
 A.write('one','initial','A saved');
 B.write('one','initial','B saved');
 A.write('one','revision','A later');
 assert.deepEqual(create(a).read('one'),{initial:'A saved',revision:'A later'});
 assert.deepEqual(create(b).read('one'),{initial:'B saved',revision:'A later'});
 A.submitted('one','initial','A saved');
 assert.equal(create(b).read('one').initial,'B saved');
 assert.equal(shared.get('one').initial,'B saved');
 B.submitted('one','initial','B saved');
 assert.equal(create(b).read('one').initial,undefined);
 assert.equal(create(a).read('one').revision,'A later');
})
