import { readFile } from 'node:fs/promises';
import { chapterForQuestion, topicCatalog } from '../02_网页源码/03_服务适配/topic-catalog.js';

const bankPath = new URL('../../a_questions/题库_v1.0.json', import.meta.url);
const questions = JSON.parse(await readFile(bankPath, 'utf8'));
if (!Array.isArray(questions) || questions.length === 0) {
  throw new Error('正式题库须为非空数组');
}

const questionIdsByChapter = new Map();
const seen = new Set();
for (const question of questions) {
  const id = question?.question_id;
  if (typeof id !== 'string' || !id.trim() || seen.has(id)) {
    throw new Error(`题号缺失或重复：${id}`);
  }
  seen.add(id);

  const match = chapterForQuestion(question);
  if (!match) {
    throw new Error(`无法映射 ${id} 的章节：${question.topic}`);
  }
  const chapterId = match.chapter.id;
  if (!questionIdsByChapter.has(chapterId)) {
    questionIdsByChapter.set(chapterId, []);
  }
  questionIdsByChapter.get(chapterId).push(id);
}

const subjects = topicCatalog.map(subject => ({
  ...subject,
  chapters: subject.chapters.map(chapter => ({
    ...chapter,
    questionIds: questionIdsByChapter.get(chapter.id) ?? []
  }))
}));

process.stdout.write(JSON.stringify({ status: 'provisional_e_mapping', subjects }, null, 2) + '\n');
