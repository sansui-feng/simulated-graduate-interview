const files = import.meta.glob('./00_院校校徽/00_反白版本/*.webp', { eager: true, query: '?inline', import: 'default' });

export const crestUrls = Object.fromEntries(Object.entries(files).map(([path, url]) =>
  [path.split('/').at(-1).replace('.webp', ''), url]));

if (crestUrls.sysu) crestUrls.lingnan = crestUrls.sysu;
