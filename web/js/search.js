import { recordOf, search, send, sourceOf, store } from './api.js';
import { deliveryNote, doing, h, pressing, safeLink, say, stockNote, total } from './dom.js';
import { renderHeader } from './main.js';
import { openRecord } from './record.js';

const view = { query: '', answer: null, linkTo: null, busy: false, error: null };
let latest = 0;

// Search other shops for a record already on the shelf.
export function searchToLink(record) {
  Object.assign(view, { query: `${record.artist ?? ''} ${record.title.replace(/\s*[([].*$/, '')}`.trim(), answer: null, linkTo: record.id });
  location.hash = 'search';
  run();
}

const show = () => { if (location.hash === '#search') renderSearch(document.querySelector('#page')); };

async function run() {
  const turn = ++latest;
  Object.assign(view, { busy: true, error: null });
  show();
  try {
    for (;;) {
      const answer = await search(view.query);
      if (turn !== latest) return;
      view.answer = answer;
      if (!answer.sources.some((s) => s.status === 'loading')) break;
      show();
      await new Promise((resolve) => setTimeout(resolve, 5000));
      if (turn !== latest) return;
    }
  } catch (error) {
    if (turn !== latest) return;
    view.error = error instanceof TypeError ? 'The app is not running. Start it again.' : error.message;
  }
  view.busy = false;
  show();
}

function result(item) {
  const following = recordOf(item.recordId);
  const target = recordOf(view.linkTo);
  const follow = (recordId) => doing(async () => {
    const { recordId: id } = await send('follow', { source: item.source, productId: item.productId, ...(recordId && { recordId }) });
    item.recordId = id;
    view.linkTo = null;
    renderHeader();
    show();
    say(recordId ? 'Shop added to your record.' : 'Added to your shelf.');
  });
  const image = safeLink(item.imageUrl);
  return h('li', {},
    image ? h('img', { src: image, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }) : h('span', { class: 'blank' }),
    h('div', {},
      h('strong', {}, item.title),
      h('div', {}, item.artist ?? h('span', { class: 'muted' }, 'Artist not given by this shop')),
      h('div', { class: 'small' }, item.versionText ?? pressing(item)),
      h('div', { class: 'small muted' }, [item.label, item.catalogueNumber, item.country, item.year].filter(Boolean).join(' · ')),
      stockNote(item) && h('div', { class: 'small warn' }, stockNote(item)),
      item.mentionedOnly && h('div', { class: 'small muted' }, 'Your search words are in the shop’s description')),
    h('div', { class: 'cost' },
      h('strong', {}, total(item)),
      h('div', { class: 'small muted' }, deliveryNote(item)),
      h('a', { class: 'small', href: safeLink(item.url), target: '_blank', rel: 'noreferrer' }, sourceOf(item.source).name)),
    following
      ? h('button', { class: 'button', type: 'button', onclick: () => openRecord(following.id) }, 'Following')
      : target
        ? h('button', { class: 'button primary', type: 'button', onclick: follow(target.id) }, 'Same pressing')
        : h('button', { class: 'button primary', type: 'button', onclick: follow() }, 'Follow'));
}

function answerPart() {
  if (view.error) return h('p', { class: 'notice warn' }, view.error);
  if (!view.answer) return view.busy && h('p', { class: 'empty' }, 'Searching the shops…');
  const { results, sources } = view.answer;
  const loading = sources.filter((s) => s.status === 'loading');
  return [
    ...loading.map((s) => h('p', { class: 'notice' }, `Reading ${sourceOf(s.id).name}’s record list. This can take a minute, and its results will appear here.`)),
    ...sources.filter((s) => s.status === 'error').map((s) => h('p', { class: 'notice warn' }, `${sourceOf(s.id).name}: ${s.message}`)),
    ...sources.filter((s) => s.status === 'ok' && s.message).map((s) => h('p', { class: 'notice small muted' }, `${sourceOf(s.id).name}: ${s.message}`)),
    results.length
      ? h('ul', { class: 'results' }, results.map(result))
      : !loading.length && h('p', { class: 'empty' }, 'No new vinyl found. Try fewer words, or only the album title.'),
  ];
}

export function renderSearch(page) {
  const target = recordOf(view.linkTo);
  const input = h('input', { type: 'search', name: 'q', value: view.query, 'aria-label': 'Artist or album', placeholder: 'Artist or album', required: true });
  const submit = (event) => {
    event.preventDefault();
    Object.assign(view, { query: input.value.trim(), answer: null });
    if (view.query) run();
  };
  const manual = store.state.sources.filter((s) => !s.automatic);
  const focused = document.activeElement?.name === 'q';
  page.replaceChildren(h('div', { class: 'page narrow' },
    h('div', { class: 'hero' },
      h('h2', {}, 'Find your ', h('em', {}, 'next record')),
      target && h('p', {}, `Choose the same pressing of “${target.title}” (${pressing(target)}). `,
        h('button', { class: 'button quiet', type: 'button', onclick: () => { view.linkTo = null; show(); } }, 'Cancel')),
      h('form', { class: 'search-form', onsubmit: submit }, input, h('button', { class: 'button primary' }, 'Search')),
      view.query && h('p', { class: 'small muted' }, 'Look by hand at ',
        manual.flatMap((s, i) => [!i ? '' : i === manual.length - 1 ? ' or ' : ', ', h('a', { href: s.searchUrl.replace('{query}', encodeURIComponent(view.query)), target: '_blank', rel: 'noreferrer' }, s.name)]),
        '. These shops don’t allow apps to check their prices.')),
    answerPart()));
  if (!view.query || focused) input.focus();
}
