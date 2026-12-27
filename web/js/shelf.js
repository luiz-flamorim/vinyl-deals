import { store } from './api.js';
import { deliveryNote, h, total } from './dom.js';
import { openRecord } from './record.js';

function tag({ best, listings }, under) {
  if (!best) return h('span', { class: 'tag none' }, h('span', {}, listings.every((l) => l.gone) ? 'Sold out' : 'Out of stock'));
  return h('span', { class: `tag${under ? ' under' : ''}` },
    h('span', {}, total(best), best.deliveryPence == null && h('small', {}, '+ delivery')));
}

function sleeve(record) {
  const { best } = record;
  const under = best && record.thresholdPence && (best.deliveredPence ?? best.pricePence) < record.thresholdPence;
  const name = `${record.title}${record.artist ? ` by ${record.artist}` : ''}`;
  const price = best ? `${total(best)}, ${deliveryNote(best)}` : 'not in stock';
  return h('li', { class: 'sleeve' },
    h('button', { type: 'button', title: name, 'aria-label': `${name}, ${price}${record.unread ? ', new price alert' : ''}`, onclick: () => openRecord(record.id) },
      record.cover ? h('img', { src: `/covers/${record.cover}`, alt: '' }) : h('span', { class: 'no-cover' }, record.title),
      tag(record, under),
      record.unread && h('span', { class: 'dot' })));
}

export function renderShelf(page) {
  const { records } = store.state;
  const hero = (...content) => h('div', { class: 'hero' }, ...content);
  if (!records.length) {
    page.replaceChildren(h('div', { class: 'page' }, hero(
      h('h2', {}, 'Your shelf ', h('em', {}, 'is empty')),
      h('p', { class: 'muted' }, 'Search for a record and follow it. Its cover and price history will live here.'),
      h('a', { class: 'button primary', href: '#search' }, 'Search for a record'))));
    return;
  }
  page.replaceChildren(h('div', { class: 'page' },
    hero(h('h2', {}, 'Records on ', h('em', {}, 'my shelf'))),
    h('ul', { class: 'shelves' }, records.map(sleeve))));
}
