import { h } from './page-elements.js';

const textBlock = (text, className) => text.trim() ? `<div class="${className}">${h(text.trim())}</div>` : '';

export function questionStem(stem, language) {
  const markers = [];
  const numbered = /(^|[\s。！？：；.!?:;])([（(]([1-9]\d*)[）)])/g;
  for (const match of stem.matchAll(numbered)) {
    if (Number(match[3]) !== markers.length + 1) continue;
    const start = match.index + match[1].length;
    markers.push({ start, label: match[2], end: start + match[2].length });
  }
  const parts = markers.map(({ label, end }, index) => ({
    label, text: stem.slice(end, markers[index + 1]?.start).trim()
  }));
  const lang = language === 'en' ? 'en' : 'zh-CN';
  const content = parts.length < 2 || parts.some(part => !part.text) ? h(stem) :
    `${textBlock(stem.slice(0, markers[0].start), 'question-intro')}
      <ol class="question-parts" role="list">${parts.map(part => `<li><span>${h(part.label)}</span><div>${h(part.text)}</div></li>`).join('')}</ol>`;
  return `<div class="stem" lang="${lang}">${content}</div>`;
}

function tableCells(line) {
  const content = line.trim().replace(/^\||\|$/g, '');
  const cells = content.split('|').map(cell => cell.trim());
  return cells.length > 1 ? cells : null;
}

function dataTable(caption, header, rows) {
  const name = caption || '题目数据表';
  return `<div class="material-table-scroll" role="region" aria-label="${h(name)}" tabindex="0"><table>
    ${caption ? `<caption>${h(caption)}</caption>` : ''}
    <thead><tr>${header.map(cell => `<th scope="col">${h(cell)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${h(cell)}</td>`).join('')}</tr>`).join('')}</tbody>
    </table></div>`;
}

export function questionMaterial(material, language) {
  const lines = material.split(/\r?\n/);
  const blocks = [];
  let prose = [];
  const flushText = () => {
    blocks.push(textBlock(prose.join('\n'), 'material-text'));
    prose = [];
  };
  let index = 0;
  while (index < lines.length) {
    const start = index;
    const header = tableCells(lines[index++]);
    if (!header) {
      prose.push(lines[start]);
      continue;
    }
    const rows = [];
    while (index < lines.length) {
      const cells = tableCells(lines[index]);
      if (!cells) break;
      rows.push(cells);
      index++;
    }
    const columnCountsMatch = rows.every(row => row.length === header.length);
    const separator = rows[0]?.every(cell => /^:?-{3,}:?$/.test(cell));
    const records = separator ? rows.slice(1) : rows;
    if (!columnCountsMatch || !records.length || header.some(cell => !cell)) {
      prose.push(...lines.slice(start, index));
      continue;
    }
    while (prose.at(-1)?.trim() === '') prose.pop();
    const caption = /^(?:表\s*[\d一二三四五六七八九十]+|table\s*\d+)/i.test(prose.at(-1)?.trim() ?? '') ? prose.pop().trim() : '';
    flushText();
    blocks.push(dataTable(caption, header, records));
  }
  flushText();
  return `<div class="material-content" lang="${language === 'en' ? 'en' : 'zh-CN'}">${blocks.join('')}</div>`;
}
