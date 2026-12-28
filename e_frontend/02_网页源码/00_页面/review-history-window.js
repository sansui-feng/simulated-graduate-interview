import { link } from './page-elements.js';

const PAGE_SIZE = 20;

function windowFor(items, requested) {
  const pages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const page = Number.isSafeInteger(requested) && requested > 0 ? Math.min(requested, pages) : 1;
  const offset = (page - 1) * PAGE_SIZE;
  return { items: items.slice(offset, offset + PAGE_SIZE), count: items.length, page, pages };
}

// Both lists keep their page when navigating the other list or returning with Back.
export function historyWindows(records, groups, route = '') {
  const match = /^(\d+)-(\d+)$/.exec(route);
  const r = windowFor(records, Number(match?.[1]));
  const g = windowFor(groups, Number(match?.[2]));
  const nav = (window, name, address) => window.pages === 1 ? '' :
    `<nav class="actions history-pager" aria-label="${name}分页">
      ${window.page > 1 ? link('上一页', address(window.page - 1), 'button secondary') : ''}
      <span>${window.page} / ${window.pages} 页 · 共 ${window.count} 条</span>
      ${window.page < window.pages ? link('下一页', address(window.page + 1), 'button secondary') : ''}
    </nav>`;
  return {
    records: r.items, groups: g.items,
    recordNav: nav(r, '逐题复盘', page => 'review/history/' + page + '-' + g.page),
    groupNav: nav(g, '整场复盘', page => 'review/history/' + r.page + '-' + page)
  };
}
