import { sourceOf, store } from './api.js';
import { day, h, moment, pounds } from './dom.js';

const W = 800, H = 260, LEFT = 52, RIGHT = 14, TOP = 14, BOTTOM = 28;
const colour = (source) => `var(--series-${(store.state.sources.findIndex((s) => s.id === source) % 6) + 1})`;

function niceStep(range) {
  return [100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000].find((step) => range / step <= 5) ?? 100000;
}

// Item prices, without delivery. A price holds until the next check, so lines move in steps.
export function priceChart(record) {
  const series = record.listings.map((listing) => ({
    name: sourceOf(listing.source).name, colour: colour(listing.source),
    points: listing.prices.map((p) => ({ time: Date.parse(p.date), pence: p.pence, inStock: p.inStock })),
  }));
  const points = series.flatMap((s) => s.points);
  const prices = [...points.map((p) => p.pence), ...(record.thresholdPence ? [record.thresholdPence] : [])];
  const step = niceStep(Math.max(...prices) - Math.min(...prices) + 400);
  const low = Math.max(0, Math.floor((Math.min(...prices) - 100) / step) * step);
  const high = Math.ceil((Math.max(...prices) + 100) / step) * step;
  let start = Math.min(...points.map((p) => p.time));
  const end = Math.max(...points.map((p) => p.time));
  const single = start === end;
  if (single) start -= 86400000;
  const x = (time) => LEFT + ((time - start) / (end - start)) * (W - LEFT - RIGHT);
  const y = (pence) => TOP + (1 - (pence - low) / (high - low)) * (H - TOP - BOTTOM);

  const svg = h('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', tabindex: 0, 'aria-label': `Price history from ${series.map((s) => s.name).join(', ')}. The same figures are in the table below.` });
  for (let value = low; value <= high; value += step) {
    svg.append(h('line', { class: 'grid', x1: LEFT, x2: W - RIGHT, y1: y(value), y2: y(value) }),
      h('text', { x: LEFT - 8, y: y(value) + 4, 'text-anchor': 'end' }, `£${value / 100}`));
  }
  const sameDay = day(new Date(start).toISOString()) === day(new Date(end).toISOString());
  const label = sameDay ? moment : day;
  if (!single) svg.append(h('text', { x: LEFT, y: H - 6 }, label(new Date(start).toISOString())));
  svg.append(h('text', { x: W - RIGHT, y: H - 6, 'text-anchor': 'end' }, label(new Date(end).toISOString())));

  for (const { points: list, colour: stroke } of series) {
    const path = list.map((p, i) => (i ? `H${x(p.time)}V${y(p.pence)}` : `M${x(p.time)} ${y(p.pence)}`)).join('');
    svg.append(h('path', { d: path, fill: 'none', style: `stroke:${stroke}`, 'stroke-width': 2, 'stroke-linejoin': 'round' }));
    const last = list.at(-1);
    svg.append(h('circle', { cx: x(last.time), cy: y(last.pence), r: 5, style: `fill:${stroke};stroke:var(--surface)`, 'stroke-width': 2 }));
  }
  if (record.thresholdPence) {
    const limit = y(record.thresholdPence);
    svg.append(h('line', { class: 'limit', x1: LEFT, x2: W - RIGHT, y1: limit, y2: limit }),
      h('text', { class: 'limit-label', x: LEFT + 6, y: limit - 6 }, `Your limit ${pounds(record.thresholdPence)}`));
  }

  // Crosshair and tooltip, by pointer or arrow keys.
  const times = [...new Set(points.map((p) => p.time))].sort((a, b) => a - b);
  const cross = h('line', { class: 'cross', y1: TOP, y2: H - BOTTOM, visibility: 'hidden' });
  const tip = h('div', { class: 'tip', hidden: true });
  svg.append(cross);
  let index = times.length - 1;
  const show = (i) => {
    index = Math.max(0, Math.min(times.length - 1, i));
    const time = times[index];
    cross.setAttribute('x1', x(time));
    cross.setAttribute('x2', x(time));
    cross.setAttribute('visibility', 'visible');
    tip.replaceChildren(h('div', { class: 'muted' }, moment(new Date(time).toISOString())),
      ...series.flatMap((s) => {
        const point = s.points.findLast((p) => p.time <= time);
        return point ? [h('div', {}, h('span', { class: 'key', style: `background:${s.colour}` }), h('strong', {}, pounds(point.pence)), ` ${s.name}${point.inStock ? '' : ' (out of stock)'}`)] : [];
      }));
    tip.hidden = false;
    const place = x(time) / W;
    tip.style.left = place > 0.5 ? 'auto' : `calc(${place * 100}% + 10px)`;
    tip.style.right = place > 0.5 ? `calc(${(1 - place) * 100}% + 10px)` : 'auto';
  };
  const hide = () => { tip.hidden = true; cross.setAttribute('visibility', 'hidden'); };
  svg.addEventListener('pointermove', (event) => {
    const box = svg.getBoundingClientRect();
    const at = ((event.clientX - box.left) / box.width) * W;
    show(times.reduce((near, time, i) => (Math.abs(x(time) - at) < Math.abs(x(times[near]) - at) ? i : near), 0));
  });
  svg.addEventListener('pointerleave', hide);
  svg.addEventListener('focus', () => { if (svg.matches(':focus-visible')) show(index); });
  svg.addEventListener('blur', hide);
  svg.addEventListener('keydown', (event) => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (move) { event.preventDefault(); show(index + move); }
  });

  const rows = series.flatMap((s) => s.points.map((p) => ({ ...p, name: s.name }))).sort((a, b) => b.time - a.time);
  return h('div', {},
    series.length > 1 && h('div', { class: 'legend' }, series.map((s) => h('span', {}, h('span', { class: 'key', style: `background:${s.colour}` }), s.name))),
    h('div', { class: 'chart' }, svg, tip),
    h('p', { class: 'small muted', style: 'margin:8px 0' }, single ? 'First price saved. The line grows each time you update. Prices don’t include delivery.' : 'Prices don’t include delivery.'),
    h('details', {}, h('summary', { class: 'small' }, 'All saved prices'),
      h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, 'Date'), h('th', {}, 'Shop'), h('th', { class: 'num' }, 'Price'))),
        h('tbody', {}, rows.map((p) => h('tr', {}, h('td', {}, moment(new Date(p.time).toISOString())), h('td', {}, p.name + (p.inStock ? '' : ' (out of stock)')), h('td', { class: 'num' }, pounds(p.pence))))))));
}
