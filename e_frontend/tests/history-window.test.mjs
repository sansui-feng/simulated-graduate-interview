import { test } from 'node:test';
import assert from 'node:assert/strict';
import { historyWindows } from '../02_网页源码/00_页面/review-history-window.js';

const items = n => Array.from({length:n}, (_,i) => i);
test('history preserves ordering and names both page dimensions in back/next links', () => {
  const groups=items(25), records=items(51);
  const first=historyWindows(records,groups);
  assert.deepEqual(first.records,records.slice(0,20));
  assert.match(first.recordNav, /review\/history\/2-1/);
  assert.match(first.groupNav, /review\/history\/1-2/);
  const second=historyWindows(records,groups,'2-2');
  assert.deepEqual(second.records,records.slice(20,40));
  assert.deepEqual(second.groups,groups.slice(20));
  assert.match(second.recordNav,/review\/history\/3-2/);
  assert.match(second.groupNav,/review\/history\/2-1/);
  const last=historyWindows(records,groups,'99-99');
  assert.deepEqual(last.records,records.slice(40));
  assert.doesNotMatch(last.recordNav,/下一页/);
  assert.equal(historyWindows([],[]).recordNav,'');
  assert.deepEqual(historyWindows(records,groups,'nonsense').groups,first.groups);
  assert.deepEqual(historyWindows(records,groups,'0-0').records,first.records);
});

test('ended-but-unfinished drafts are bounded independently of completed history', () => {
  const all=items(51), listing=historyWindows(all,all,'2-2-2',all);
  assert.deepEqual(listing.stopped,all.slice(20,40));
  assert.match(listing.stoppedNav,/2-2-3/);
  assert.match(listing.recordNav,/3-2-2/);
  assert.match(listing.groupNav,/2-3-2/);
});
