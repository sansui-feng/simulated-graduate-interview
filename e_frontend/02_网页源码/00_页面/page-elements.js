export const modes = {
  random: ['随机练习', '↝', '从经金题库随机抽题，走完初答、追问和重答。'],
  topic: ['专题练习', '▤', '按知识点、题型和语言筛选，集中练一个方向。'],
  mock: ['模拟面试', '◉', '两段限时口答。停录后锁定，自动进入下一环节。']
};

export const h = text => String(text ?? '').replace(/[&<>"']/g, mark => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[mark]));
export const safeLink = url => /^https?:\/\//i.test(url ?? '') ? url : '';
export const formatTime = seconds => String(Math.floor(seconds / 60)).padStart(2, '0') + ':' + String(seconds % 60).padStart(2, '0');
export const button = (label, action, classes = 'button secondary', attrs = '') =>
  `<button type="button" class="${classes}" data-action="${action}" ${attrs}>${label}</button>`;
export const link = (label, route, classes = 'button secondary') =>
  `<a class="${classes}" href="#/${route}">${label}</a>`;
export const info = (body, kind = '') => `<div class="notice ${kind}" role="${kind === 'error' ? 'alert' : 'status'}">${body}</div>`;
export const title = (heading, description = '', label = '') =>
  `<header class="page-title">${label ? `<p class="overline">${label}</p>` : ''}<h1 tabindex="-1">${heading}</h1>${description ? `<p>${description}</p>` : ''}</header>`;

export function option(value, label, selected) {
  return `<option value="${h(value)}" ${value === selected ? 'selected' : ''}>${h(label)}</option>`;
}

export function sectionNav(items) {
  return `<nav class="section-nav" aria-label="本页目录">${items.map(([id, label]) =>
    `<button type="button" class="text-button" data-section-jump="${h(id)}"${id === 'learning-extension' ? ' hidden' : ''}>${h(label)}</button>`).join('')}</nav>`;
}
