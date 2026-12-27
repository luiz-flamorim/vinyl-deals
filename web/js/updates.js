import { loadState, send, sourceOf, store } from './api.js';
import { doing, h, moment, say } from './dom.js';
import { render, renderHeader } from './main.js';

const box = h('section', { class: 'update-now' });
let polling = false;

const shopErrors = () => store.state.update.errors.map((error) => `${sourceOf(error.source).name}: ${error.message}`).join(' ');

function statusText() {
  const { running, done, total, skipped, finishedAt } = store.state.update;
  if (running) return `Checking prices: ${done} of ${total}`;
  // After a restart, the newest saved check says when prices were last updated.
  const last = finishedAt ?? store.state.records
    .flatMap((r) => r.listings.filter((l) => sourceOf(l.source).automatic).map((l) => l.checkedAt)).sort().at(-1);
  return [last ? `Last updated ${moment(last)}.` : 'Not updated yet.', skipped && `${skipped} checked recently, so left alone.`, shopErrors()].filter(Boolean).join(' ');
}

function draw() {
  const { running } = store.state.update;
  const start = doing(async () => { await send('update-now'); draw(); followUpdate(); });
  box.replaceChildren(h('h3', {}, 'Prices'),
    h('div', { class: 'inline-form', style: 'align-items:center' },
      h('button', { class: 'button', type: 'button', disabled: running || !store.state.records.length, onclick: start }, running ? 'Updating…' : 'Update now'),
      h('p', { class: 'small muted', role: 'status' }, statusText())));
}

// The block shown in Settings.
export function updateNow() {
  draw();
  return box;
}

// Keeps the page in step with a running update, even after Settings is closed.
export async function followUpdate() {
  if (polling || !store.state.update.running) return;
  polling = true;
  try {
    while (store.state.update.running) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await loadState();
      renderHeader();
      if (box.isConnected) draw();
    }
    if (document.querySelector('.shelves')) render();
    say(shopErrors() || 'Prices updated.');
  } catch {
    say('Lost contact with the app. Is it still running?');
  } finally {
    polling = false;
  }
}
