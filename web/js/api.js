// The page's copy of the server state. Every change comes back with a fresh one.
export const store = { state: null };

async function read(response) {
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

export async function loadState() {
  store.state = await read(await fetch('/api/state'));
}

export const search = async (query) => read(await fetch(`/api/search?q=${encodeURIComponent(query)}`));

export async function send(action, body = {}) {
  const answer = await read(await fetch(`/api/${action}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }));
  store.state = answer.state;
  return answer.result;
}

export const sourceOf = (id) => store.state.sources.find((s) => s.id === id);
export const recordOf = (id) => store.state.records.find((r) => r.id === id);
