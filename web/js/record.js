import { recordOf, send, sourceOf, store } from './api.js';
import { priceChart } from './chart.js';
import { closeButton, deliveryNote, doing, h, moment, pounds, pressing, safeLink, say, stockNote, total } from './dom.js';
import { render } from './main.js';
import { searchToLink } from './search.js';

const dialog = document.querySelector('#record-dialog');

function shopRow(record, listing) {
  const url = safeLink(listing.url);
  const name = sourceOf(listing.source).name;
  const remove = doing(async () => {
    await send('remove-listing', { recordId: record.id, source: listing.source, productId: listing.productId });
    refresh(record.id);
  });
  return h('tr', {},
    h('td', {}, url ? h('a', { href: url, target: '_blank', rel: 'noreferrer' }, name) : name,
      stockNote({ ...listing, releaseDate: record.releaseDate }) && h('div', { class: 'small warn' }, stockNote({ ...listing, releaseDate: record.releaseDate })),
      listing.differences.length > 0 && h('div', { class: 'small warn' }, `Check the pressing. ${listing.differences.join('; ')}`)),
    h('td', { class: 'num' }, pounds(listing.pricePence), listing.wasPence && h('div', { class: 'small muted' }, `was ${pounds(listing.wasPence)}`)),
    h('td', { class: 'num' }, listing.deliveredPence == null
      ? h('span', { class: 'muted' }, 'Delivery unknown')
      : [h('strong', {}, total(listing)), h('div', { class: 'small muted' }, deliveryNote(listing))]),
    h('td', { class: 'small' }, moment(listing.checkedAt)),
    h('td', {}, record.listings.length > 1 && h('button', { class: 'button quiet small', type: 'button', onclick: remove, 'aria-label': `Remove ${name}` }, 'Remove')));
}

function manualForm(record) {
  const shops = store.state.sources.filter((s) => !s.automatic);
  const save = doing(async (event) => {
    const form = new FormData(event.target);
    await send('manual-price', { recordId: record.id, source: form.get('source'), price: form.get('price'), url: form.get('url').trim() });
    refresh(record.id);
    say('Price saved.');
  });
  return h('details', {}, h('summary', {}, 'Add a price by hand'),
    h('p', { class: 'small muted', style: 'margin:8px 0 12px' }, 'For shops that don’t allow apps to check their prices. Compare the pressing first.'),
    h('form', { class: 'inline-form', onsubmit: save },
      h('label', {}, 'Shop', h('select', { name: 'source' }, shops.map((s) => h('option', { value: s.id }, s.name)))),
      h('label', {}, 'Price £', h('input', { class: 'price', name: 'price', inputmode: 'decimal', required: true })),
      h('label', {}, 'Link (optional)', h('input', { name: 'url', type: 'url' })),
      h('button', { class: 'button' }, 'Save price')));
}

function fact(name, value) {
  return value && h('div', {}, h('dt', {}, name), h('dd', {}, value));
}

function refresh(id) {
  render();
  openRecord(id);
}

export function openRecord(id) {
  const record = recordOf(id);
  const { best } = record;
  const save = (action, field) => doing(async (event) => {
    await send(action, { recordId: id, [field]: new FormData(event.target).get(field) });
    refresh(id);
    say('Saved.');
  });
  const unfollow = doing(async () => {
    if (!confirm(`Stop following “${record.title}”? Its price history will be deleted.`)) return;
    await send('unfollow', { recordId: id });
    dialog.close();
    render();
  });

  dialog.replaceChildren(
    record.cover ? h('div', { class: 'glow' }, h('img', { src: `/covers/${record.cover}`, alt: '' })) : '',
    h('div', { class: 'dialog-head' },
      h('div', {}, h('h2', { id: 'record-title' }, record.title), record.artist && h('p', { class: 'byline' }, h('em', {}, record.artist))),
      closeButton(dialog)),
    h('div', { class: 'record-top' },
      record.cover ? h('img', { src: `/covers/${record.cover}`, alt: `Cover of ${record.title}` }) : h('span', { class: 'blank' }),
      h('div', {},
        best
          ? h('p', { class: 'best' }, h('strong', {}, total(best)), `at ${sourceOf(best.source).name}, ${deliveryNote(best)}`)
          : h('p', { class: 'warn' }, 'Not in stock at any shop you follow'),
        h('dl', { class: 'facts' },
          fact('Pressing', pressing(record)), fact('Label', record.label), fact('Catalogue no.', record.catalogueNumber),
          fact('Released', [record.country, record.year, record.reissue && 'reissue'].filter(Boolean).join(' '))),
        !record.artist && h('form', { class: 'inline-form', onsubmit: save('artist', 'artist'), style: 'margin-bottom:14px' },
          h('label', {}, record.artistSuggestion ? 'Is this the right artist? (the shop doesn’t say)' : 'Artist (the shop doesn’t say)',
            h('input', { name: 'artist', required: true, value: record.artistSuggestion })),
          h('button', { class: 'button' }, 'Save')),
        h('form', { class: 'inline-form', onsubmit: save('threshold', 'price') },
          h('label', {}, 'Alert me below £',
            h('input', { class: 'price', name: 'price', inputmode: 'decimal', value: record.thresholdPence ? (record.thresholdPence / 100).toFixed(2) : '' })),
          h('button', { class: 'button primary' }, 'Save')),
        h('p', { class: 'small muted', style: 'margin-top:6px' }, 'Counts delivery when the rate is known. Leave empty for no alert.'))),
    h('section', {}, h('h3', {}, 'Price history'), priceChart(record)),
    h('section', {}, h('h3', {}, 'Shops'),
      h('div', { class: 'table-wrap' }, h('table', {},
        h('thead', {}, h('tr', {}, h('th', {}, 'Shop'), h('th', { class: 'num' }, 'Price'), h('th', { class: 'num' }, 'Delivered'), h('th', {}, 'Last checked'), h('th', {}))),
        h('tbody', {}, record.listings.map((listing) => shopRow(record, listing)))))),
    h('section', {}, manualForm(record)),
    h('div', { class: 'actions' },
      h('button', { class: 'button', type: 'button', onclick: () => { dialog.close(); searchToLink(record); } }, 'Find at other shops'),
      h('button', { class: 'button danger', type: 'button', onclick: unfollow }, 'Stop following')));
  if (!dialog.open) dialog.showModal();
}
