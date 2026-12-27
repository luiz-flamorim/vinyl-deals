import { recordOf, send, sourceOf, store } from './api.js';
import { closeButton, doing, h, moment, pounds, safeLink } from './dom.js';
import { render } from './main.js';
import { openRecord } from './record.js';

const dialog = document.querySelector('#alerts-dialog');
const read = (id) => doing(async () => { await send('read', { id }); render(); openAlerts(); });

function note(item) {
  const record = recordOf(item.recordId);
  const link = safeLink(record.listings.find((l) => l.source === item.source)?.url);
  return h('article', { class: `note${item.read ? '' : ' unread'}` },
    h('strong', {}, record.title),
    h('p', {}, `${pounds(item.pence)} at ${sourceOf(item.source)?.name ?? item.source}, below your limit of ${pounds(item.thresholdPence)}`),
    h('p', { class: 'small muted' }, `${moment(item.date)}. ${item.deliveryKnown ? 'Includes delivery.' : 'Delivery is extra: the rate is unknown.'}`),
    h('div', { class: 'inline-form' },
      link && h('a', { class: 'button', href: link, target: '_blank', rel: 'noreferrer' }, 'Go to shop'),
      h('button', { class: 'button', type: 'button', onclick: () => { dialog.close(); openRecord(record.id); } }, 'Details'),
      !item.read && h('button', { class: 'button quiet', type: 'button', onclick: read(item.id) }, 'Mark as read')));
}

export function openAlerts() {
  const notes = store.state.notifications;
  dialog.replaceChildren(
    h('div', { class: 'dialog-head' }, h('h2', { id: 'alerts-title' }, 'Price ', h('em', {}, 'alerts')),
      closeButton(dialog)),
    ...(notes.some((n) => !n.read) ? [h('button', { class: 'button', type: 'button', style: 'margin-bottom:14px', onclick: read('all') }, 'Mark all as read')] : []),
    ...(notes.length ? notes.map(note) : [h('p', { class: 'muted' }, 'No alerts yet. Open a record on your shelf and set a price limit. You’ll see it here when a price drops below it.')]));
  if (!dialog.open) dialog.showModal();
}
