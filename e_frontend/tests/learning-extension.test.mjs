import test from 'node:test';import assert from 'node:assert/strict';
import {officialURL,playerURL,learningMarkup,learningLayout} from '../02_网页源码/00_页面/learning-extension.js';
const valid={type:'bilibili',platform:'bilibili',kind:'video',category:'finance_case',verification:'public_finance_metadata',match_level:'topic',author_id:'verified-source-id',title:'教学材料',author:'目录作者',locator:'P1 · 11:05',scope:'扩展讲解，不是本题标准答案',url:'https://www.bilibili.com/video/BV1S3411g7Gh/?p=1&t=665',playback:{bvid:'BV1S3411g7Gh',part:1,start_seconds:665}};
test('official player preserves location and disables autoplay',()=>{const u=new URL(playerURL(valid));assert.equal(u.origin,'https://player.bilibili.com');assert.equal(u.searchParams.get('bvid'),'BV1S3411g7Gh');assert.equal(u.searchParams.get('p'),'1');assert.equal(u.searchParams.get('t'),'665');assert.equal(u.searchParams.get('autoplay'),'0');assert.equal(officialURL(valid),valid.url)});
test('reject untrusted host/mismatched ID; Douyin only links',()=>{assert.equal(officialURL({...valid,url:'https://bilibili.com.invalid/video/BV1S3411g7Gh/'}),'');assert.equal(playerURL({...valid,playback:{...valid.playback,bvid:'BV0000000000'}}),'');const d={...valid,type:'douyin',platform:'douyin',url:'https://jingxuan.douyin.com/m/video/7677435837969157428',playback:null};assert.ok(officialURL(d));assert.equal(playerURL(d),'')});
test('all no-match error loading and offline states keep the tabs and video panel hidden',()=>{
  const q={topic:'投资学 > 资产定价'};
  for(const status of ['no_match','search_incomplete','offline','loading']){
    assert.equal(learningMarkup(q,{status,material:null}),'');
  }
  const page=learningLayout('答题','<form>答题内容</form>');
  assert.match(page,/data-learning-tabs hidden/);
  assert.match(page,/data-learning-slot hidden/);
  assert.match(page,/data-learning-original><form>答题内容<\/form>/);
});
test('matched video has its own layout, escaped metadata and no eager iframe',()=>{
  const q={topic:'经济学 > 利率'};
  const m=learningMarkup(q,{status:'recommended',material:{...valid,title:'<img onerror=alert(1)>',note:'与题目相关'}});
  assert.match(m,/&lt;img/);
  assert.match(m,/加载播放器/);
  assert.match(m,/财经白名单/);
  assert.match(m,/拓展知识点.*利率/);
  assert.match(m,/返回答题/);
  assert.match(m,/在原站观看/);
  assert.doesNotMatch(m,/<iframe|search\.bilibili\.com/);
});
test('reject subject-only, former school courses, articles and missing identity',()=>{for(const fields of [{match_level:'subject'},{match_level:undefined},{verification:'public_video_metadata'},{kind:'article'},{author_id:''},{category:'school_course'}]){const item={...valid,...fields};assert.equal(officialURL(item),'');assert.equal(learningMarkup({}, {status:'recommended',material:item}),'')}});
