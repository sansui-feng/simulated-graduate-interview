import assert from 'node:assert/strict';
import { readdir } from 'node:fs/promises';
import test from 'node:test';
import { schoolThemes, targetSchool, themeFor } from '../02_网页源码/01_视觉样式/school-themes.js';
import { campusPhotoFor, campusPrograms, migrateTarget, programsFor } from '../02_网页源码/03_服务适配/target-programs.js';

test('the six schools expose 26 distinct options across all 15 supplied backgrounds', async () => {
  assert.deepEqual(Object.keys(schoolThemes), ['tsinghua', 'pku', 'fudan', 'sjtu', 'ruc', 'sysu']);
  assert.deepEqual(Object.keys(campusPrograms), Object.keys(schoolThemes));
  const files = await readdir(new URL('../02_网页源码/01_视觉样式/经管院校背景图_自然版/', import.meta.url));
  const imageIds = files.filter(file => file.endsWith('.webp')).map(file => file.slice(0, 2)).sort();
  const referenced = new Set();
  let size = 0;
  for (const [school, { name }] of Object.entries(schoolThemes)) {
    assert.equal(targetSchool(name), school);
    const programs = programsFor(school);
    assert.equal(new Set(programs.map(([project]) => project)).size, programs.length);
    for (const [project, photo] of programs) {
      assert.equal(campusPhotoFor(school, project), photo);
      referenced.add(photo);
    }
    const defaultPhoto = campusPhotoFor(school, '另一个自定义项目');
    assert.ok(imageIds.includes(defaultPhoto));
    size += programs.length;
  }
  assert.equal(size, 26);
  assert.deepEqual([...referenced].sort(), imageIds);
  assert.deepEqual(programsFor('neutral'), []);
  assert.equal(campusPhotoFor('neutral', '自定义'), '');
});

test('legacy Lingnan targets migrate while custom schools and programs remain editable', () => {
  assert.deepEqual(migrateTarget({ target: '中山大学岭南学院', theme: 'lingnan', weekly: 2 }),
    { target: '中山大学', theme: 'sysu', targetProgram: '岭院 MF', weekly: 2 });
  assert.equal(migrateTarget({ target: '中山大学岭南学院', targetProgram: '', theme: 'auto' }).targetProgram, '');
  const saved = { target: '示例财经大学', targetProgram: '金融数据科学', theme: 'auto' };
  assert.deepEqual(migrateTarget(saved), saved);
  assert.equal(themeFor(saved), 'neutral');
  assert.equal(themeFor({ target: '浙江大学', theme: 'zju' }), 'neutral');
});
