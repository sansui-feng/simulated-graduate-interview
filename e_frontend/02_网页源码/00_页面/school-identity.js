import { crestUrls } from '../01_视觉样式/school-crests.js';
import { h } from './page-elements.js';

export function schoolCrest(id, name, decorative = false) {
  const url = Object.hasOwn(crestUrls, id) ? crestUrls[id] : null;
  const school = id === 'lingnan' ? '中山大学' : name;
  return url ? `<img class="school-crest" src="${h(url)}" alt="${decorative ? '' : h(school + '校徽')}" width="72" height="72">` : '';
}
