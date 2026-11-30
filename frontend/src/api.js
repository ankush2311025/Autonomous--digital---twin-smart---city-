const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    throw new Error(`API ${path} failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  getState: () => request('/state'),
  start: () => request('/control/start', { method: 'POST' }),
  pause: () => request('/control/pause', { method: 'POST' }),
  step: () => request('/control/step', { method: 'POST' }),
  reset: (payload) =>
    request('/control/reset', { method: 'POST', body: JSON.stringify(payload) }),
  triggerAccident: (edgeId) =>
    request('/control/trigger-accident', {
      method: 'POST',
      body: JSON.stringify({ edge_id: edgeId }),
    }),
  clearAccident: () =>
    request('/control/clear-accident', { method: 'POST', body: JSON.stringify({}) }),
  dispatchAmbulance: (accidentEdge) =>
    request('/control/dispatch-ambulance', {
      method: 'POST',
      body: JSON.stringify({ origin_edge: 'W1_J1', accident_edge: accidentEdge }),
    }),
  exportCsv: () => request('/export-csv', { method: 'POST' }),
};
