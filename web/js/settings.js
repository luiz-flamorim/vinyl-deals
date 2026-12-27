import { send, store } from './api.js';
import { closeButton, doing, h, say } from './dom.js';
import { render } from './main.js';
import { updateNow } from './updates.js';

const dialog = document.querySelector('#settings-dialog');

export function openSettings() {
  const { sources, postcode, version } = store.state;
  const check = doing(async () => {
    await send('check-version');
    render();
    say(store.state.newVersion ? `Version ${store.state.newVersion} is ready. Use the Get version button at the top.` : 'You have the newest version.');
  });
  const save = doing(async (event) => {
    const form = new FormData(event.target);
    await send('settings', { postcode: form.get('postcode'), delivery: Object.fromEntries(sources.map((s) => [s.id, form.get(s.id)])) });
    dialog.close();
    render();
    say('Settings saved.');
  });
  dialog.replaceChildren(
    h('div', { class: 'dialog-head' }, h('h2', { id: 'settings-title' }, 'Settings'),
      closeButton(dialog)),
    updateNow(),
    h('form', { class: 'stack', onsubmit: save },
      h('label', {}, 'Your postcode', h('input', { name: 'postcode', value: postcode, required: true, autocomplete: 'postal-code' })),
      h('p', { class: 'small muted' }, 'What each shop charges to send you one record. Its basket or checkout page will tell you. Leave it empty if you don’t know.'),
      sources.map((s) => h('label', {}, `${s.name} £`, h('input', { name: s.id, inputmode: 'decimal', placeholder: 'Unknown', value: s.flatPence == null ? '' : (s.flatPence / 100).toFixed(2) }))),
      h('button', { class: 'button primary' }, 'Save')),
    h('div', { class: 'inline-form', style: 'margin-top:22px;align-items:center' },
      h('span', { class: 'small muted' }, `Version ${version}`),
      h('button', { class: 'button', type: 'button', onclick: check }, 'Check for a new version')),
    h('p', { class: 'small muted', style: 'margin-top:16px' }, 'Larger covers and artist suggestions come from ',
      h('a', { href: 'https://musicbrainz.org', target: '_blank', rel: 'noreferrer' }, 'MusicBrainz'), ' and the ',
      h('a', { href: 'https://coverartarchive.org', target: '_blank', rel: 'noreferrer' }, 'Cover Art Archive'), '.'));
  dialog.showModal();
}
