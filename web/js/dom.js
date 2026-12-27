const SVG = new Set(['svg', 'g', 'path', 'line', 'circle', 'text', 'rect']);

// h('p', { class: 'x', onclick }, 'text', child). Text is never parsed as HTML.
export function h(tag, props = {}, ...children) {
  const node = SVG.has(tag) ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.flat().filter((c) => c != null && c !== false && c !== ''));
  return node;
}

export const closeButton = (dialog) => h('button', { class: 'button round', type: 'button', 'aria-label': 'Close', onclick: () => dialog.close() }, '✕');

const message = document.querySelector('#message');
let timer;
export function say(text) {
  // An open dialog covers the page, so the message has to sit inside it.
  (document.querySelector('dialog[open]') ?? document.body).append(message);
  message.textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => { message.textContent = ''; }, 5000);
}

// Runs an action, disables its button meanwhile, and shows any error.
export const doing = (action) => async (event) => {
  event.preventDefault();
  const button = event.submitter ?? event.currentTarget;
  button.disabled = true;
  try {
    await action(event);
  } catch (error) {
    say(error instanceof TypeError ? 'The app is not running. Start it again.' : error.message);
  } finally {
    button.disabled = false;
  }
};

export const pounds = (pence) => `£${(pence / 100).toFixed(2)}`;
export const day = (iso) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
export const moment = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
export const safeLink = (url) => (url?.startsWith('https://') ? url : null);

export const pressing = (item) => [
  (item.discCount > 1 ? `${item.discCount}x` : '') + item.format,
  item.colour && `${item.colour} vinyl`,
  item.weightGrams && `${item.weightGrams}g`,
  ...(item.editions ?? []),
].filter(Boolean).join(', ');

export function deliveryNote(item) {
  if (item.deliveryPence == null) return '+ delivery (unknown)';
  return item.deliveryPence === 0 ? 'free delivery' : `includes ${pounds(item.deliveryPence)} delivery`;
}
export const total = (item) => pounds(item.deliveredPence ?? item.pricePence);

export function stockNote(item) {
  if (item.gone) return 'Sold out or no longer listed';
  if (!item.inStock) return 'Out of stock';
  if (item.preOrder) return item.releaseDate ? `Pre-order, out ${day(item.releaseDate)}` : 'Pre-order';
  return null;
}
