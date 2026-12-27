import { openAlerts } from './alerts.js';
import { loadState, send, store } from './api.js';
import { doing, h } from './dom.js';
import { renderSearch } from './search.js';
import { openSettings } from './settings.js';
import { renderShelf } from './shelf.js';
import { followUpdate } from './updates.js';

const pages = { shelf: renderShelf, search: renderSearch };
const page = document.querySelector('#page');

// Shown on mouse over and keyboard focus, and read out by screen readers.
function tip(selector, text) {
  const button = document.querySelector(selector);
  button.dataset.tip = text;
  button.setAttribute('aria-label', text);
}

export function renderHeader() {
  const unread = store.state.notifications.filter((n) => !n.read).length;
  const count = document.querySelector('#alerts .count');
  count.hidden = !unread;
  count.textContent = unread;
  tip('#alerts', unread ? `Price alerts: ${unread} new` : 'Price alerts: none new');
  const button = document.querySelector('#new-version');
  button.hidden = !store.state.newVersion;
  if (!button.disabled) button.textContent = `Get version ${store.state.newVersion}`;
  tip('#settings', store.state.postcode ? `Settings: delivering to ${store.state.postcode}` : 'Settings: add your postcode');
}

export function render() {
  const name = Object.hasOwn(pages, location.hash.slice(1)) ? location.hash.slice(1) : 'shelf';
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === `#${name}`) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  renderHeader();
  pages[name](page);
}

const installVersion = doing(async ({ currentTarget: button }) => {
  const { newVersion } = store.state;
  button.textContent = 'Installing…';
  try {
    await send('install-version');
    // The app restarts itself. Reload once the new version answers.
    for (let i = 0; i < 40; i++) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const running = await fetch('/api/state').then((r) => r.json()).catch(() => null);
      if (running?.version === newVersion) return location.reload();
    }
    throw new Error('The app did not restart. Close its window and start it again.');
  } catch (error) {
    button.textContent = `Get version ${newVersion}`;
    throw error;
  }
});

document.querySelector('#new-version').addEventListener('click', installVersion);
document.querySelector('#alerts').addEventListener('click', openAlerts);
document.querySelector('#settings').addEventListener('click', openSettings);

try {
  await loadState();
  addEventListener('hashchange', render);
  render();
  followUpdate();
} catch (error) {
  page.replaceChildren(h('p', { class: 'empty' }, `Could not load your records: ${error.message}`));
}
